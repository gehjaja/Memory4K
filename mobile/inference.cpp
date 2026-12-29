#include <jni.h>
#include "llama.h"
#include <string>
#include <vector>
#include <memory>
#include <mutex>
#include <algorithm>
#include <stdexcept>
#include <chrono>

// This process only accepts the SHA-256 checked Qwen3-4B-Instruct-2507 file.
// Cache read-only weights, not KV or generated text. A fresh context per question.
namespace {
std::mutex gate;
using Model=std::unique_ptr<llama_model,decltype(&llama_model_free)>;
Model weights(nullptr,&llama_model_free);
std::string bytes(JNIEnv* env,jbyteArray arr){
    std::string s(env->GetArrayLength(arr),0);
    env->GetByteArrayRegion(arr,0,s.size(),reinterpret_cast<jbyte*>(s.data()));
    return s;
}
std::string run(const std::string& path,const std::string& system,const std::string& user,int format,int timeout){
    using Clock=std::chrono::steady_clock;
    const auto deadline=Clock::now()+std::chrono::seconds(timeout);
    if(!weights){
        llama_backend_init();
        auto mp=llama_model_default_params();
        mp.n_gpu_layers=0;
        mp.use_mmap=true;
        weights.reset(llama_model_load_from_file(path.c_str(),mp));
        if(!weights)throw std::runtime_error("无法加载 Qwen，请检查可用内存或重新导入模型。");
    }
    const auto* vocab=llama_model_get_vocab(weights.get());
    // Parse control tokens only in the fixed chat template. In particular, never
    // expand or rewrite a user-supplied '<|' sequence inside the byte-limited memory.
    std::vector<llama_token> tokens;
    auto append=[&](const std::string& s,bool special){
        const bool initial=tokens.empty();
        const int n=-llama_tokenize(vocab,s.data(),s.size(),nullptr,0,initial,special);
        if(n<1||tokens.size()+n>22800) throw std::runtime_error("本地模型输入过长。");
        const size_t offset=tokens.size();
        tokens.resize(offset+n);
        if(llama_tokenize(vocab,s.data(),s.size(),tokens.data()+offset,n,initial,special)!=n)
            throw std::runtime_error("分词失败。");
    };
    append("<|im_start|>",true);
    append("system\n"+system,false);
    append("<|im_end|>\n<|im_start|>",true);
    append("user\n"+user,false);
    append("<|im_end|>\n<|im_start|>assistant\n",true);
    const int count=static_cast<int>(tokens.size());
    auto cp=llama_context_default_params();
    const int maxNew=format?1024:300;
    cp.n_ctx=std::max(1024,count+maxNew+32);
    cp.n_batch=256;
    cp.n_ubatch=128;
    cp.n_threads=4;
    cp.n_threads_batch=4;
    cp.no_perf=true;
    std::unique_ptr<llama_context,decltype(&llama_free)> ctx(llama_init_from_model(weights.get(),cp),&llama_free);
    if(!ctx)throw std::runtime_error("可用内存不足，无法创建推理上下文。");
    auto opts=llama_sampler_chain_default_params();
    std::unique_ptr<llama_sampler,decltype(&llama_sampler_free)> chain(llama_sampler_chain_init(opts),&llama_sampler_free);
    if(format){
        const std::string actions=format==2?R"g("\"keep\"" | "\"rewrite\"")g":R"g("\"keep\"" | "\"add\"" | "\"rewrite\"")g";
        const std::string grammar=std::string(R"g(root ::= "{" ws "\"reply\"" ws ":" ws str ws "," ws "\"action\"" ws ":" ws action ws "," ws "\"memory\"" ws ":" ws str ws "," ws "\"reason\"" ws ":" ws str ws "}"
str ::= "\"" ([^"\\\x00-\x1F] | "\\" (["\\/bfnrt] | "u" [a-fA-F0-9]{4}))* "\""
ws ::= [ \t\n\r]{0,8}
action ::= )g")+actions+"\n";
        auto* g=llama_sampler_init_grammar(vocab,grammar.c_str(),"root");
        if(!g)throw std::runtime_error("无法约束本地模型输出。");
        llama_sampler_chain_add(chain.get(),g);
    }
    llama_sampler_chain_add(chain.get(),llama_sampler_init_greedy());
    auto decode=[&](llama_token* data,int n){
        if(Clock::now()>deadline)throw std::runtime_error("本地推理超时，可在 API 配置中调高超时。");
        if(llama_decode(ctx.get(),llama_batch_get_one(data,n))!=0)throw std::runtime_error("本地推理失败，原记忆未改动。");
    };
    for(int i=0;i<count;i+=256)decode(tokens.data()+i,std::min(256,count-i));
    std::string out;
    for(int i=0;i<maxNew;i++){
        auto id=llama_sampler_sample(chain.get(),ctx.get(),-1);
        if(llama_vocab_is_eog(vocab,id))break;
        char buf[2048];
        int n=llama_token_to_piece(vocab,id,buf,sizeof(buf),0,false);
        if(n<0)throw std::runtime_error("模型输出编码错误。");
        out.append(buf,n);
        decode(&id,1);
    }
    return out;
}
}
extern "C" JNIEXPORT jbyteArray JNICALL
Java_cn_memory4k_lab_Native_infer(JNIEnv* env,jclass,jbyteArray path,jbyteArray system,jbyteArray user,jint format,jint timeout){
    std::lock_guard<std::mutex> lock(gate);
    try{
        const auto s=run(bytes(env,path),bytes(env,system),bytes(env,user),format,timeout);
        jbyteArray arr=env->NewByteArray(s.size());
        if(arr)env->SetByteArrayRegion(arr,0,s.size(),reinterpret_cast<const jbyte*>(s.data()));
        return arr;
    }catch(const std::exception& e){
        env->ThrowNew(env->FindClass("java/lang/IllegalStateException"),e.what());
        return nullptr;
    }
}
extern "C" JNIEXPORT void JNICALL
Java_cn_memory4k_lab_Native_release(JNIEnv*,jclass){
    std::lock_guard<std::mutex> lock(gate);
    weights.reset();
}
