"""Upgrade an isolated copy of a v1 archive, preserving old experiments."""
from pathlib import Path
import tempfile
import sqlite3
import unittest
from contextlib import closing

import store


class Upgrade(unittest.TestCase):
    def test_populated_v1(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'copy.db'
            # Use only the old SQL schema, with synthetic records, no user data.
            with closing(sqlite3.connect(db)) as c,c:
                c.executescript("""
                CREATE TABLE slots(id INTEGER PRIMARY KEY, config TEXT NOT NULL);
                CREATE TABLE branches(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL,
                  parent INTEGER, persona TEXT NOT NULL, cap INTEGER NOT NULL CHECK(cap IN (1024,4096,16384)),
                  memory TEXT NOT NULL,ttl INTEGER DEFAULT 0,dates TEXT DEFAULT '[]',
                  manual INTEGER DEFAULT 0,slot INTEGER REFERENCES slots(id),rev INTEGER DEFAULT 0,
                  CHECK(length(CAST(memory AS BLOB))<=cap));
                CREATE TABLE journal(id INTEGER PRIMARY KEY, branch INTEGER, stamp TEXT, model TEXT,
                   input TEXT,reply TEXT,before TEXT,after TEXT,action TEXT,reason TEXT,proposal TEXT);
                CREATE TABLE probes(id INTEGER PRIMARY KEY,branch INTEGER,stamp TEXT,model TEXT,
                   rev INTEGER,persona TEXT,memory TEXT,cap INTEGER,questions TEXT,answers TEXT);
                INSERT INTO slots VALUES(1,'{"provider":"local","name":"示例","model":"test","secret":"placeholder-only"}');
                INSERT INTO branches VALUES(1,'初始',NULL,'说明',4096,'旧记忆',0,'[123456]',1,1,7);
                INSERT INTO journal VALUES(1,1,'时间','模型','旧问题','旧回复','','旧记忆','新增','依据',NULL);
                INSERT INTO journal VALUES(2,1,'时间','模型','第二次','回复','旧记忆','旧记忆','暂缓','待审','新提案');
                INSERT INTO probes VALUES(1,1,'时间','模型',7,'说明','旧记忆',4096,'["问题"]','["答"]');
                """)
                def rows():
                    return [c.execute('SELECT * FROM '+t).fetchall() for t in ('branches','slots','journal','probes')]
                prior=rows()
                store.initialize(db)
                store.initialize(db)
                self.assertEqual(prior,rows())
                s=store.dispatch(db,'state',{})
                self.assertNotIn('placeholder-only',str(s))
                self.assertEqual(s['shots'][0]['answers'],['答'])
                self.assertEqual(s['reviews'],[])
                store.dispatch(db,'reject',dict(branch=1,rev=7,proposal=2))
                self.assertEqual(store.dispatch(db,'state',{})['branch']['memory'],'旧记忆')
                self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')


if __name__=='__main__':
    unittest.main()

