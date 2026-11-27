import json, sqlite3, tempfile, unittest
from pathlib import Path
import catalog_state as c


def fixture(db):
    db.executescript('''
    CREATE TABLE config(k TEXT PRIMARY KEY,v TEXT);
    CREATE TABLE source(url TEXT PRIMARY KEY,body TEXT);
    CREATE TABLE v8_results(url TEXT PRIMARY KEY,status TEXT,pid TEXT,reason TEXT,at TEXT);
    CREATE TABLE v8_decisions(url TEXT,pid TEXT,stage TEXT,result TEXT,at TEXT);
    CREATE TABLE v81_alternatives(url TEXT,pid TEXT,kind TEXT,result TEXT,at TEXT);
    CREATE TABLE pilot_done(url TEXT PRIMARY KEY,at TEXT);
    CREATE TABLE search_done(url TEXT PRIMARY KEY,truncated INT,notes TEXT);
    CREATE TABLE pilot_searches(url TEXT,method TEXT);
    CREATE TABLE details(pid TEXT PRIMARY KEY,body TEXT,at TEXT);
    INSERT INTO config VALUES('v8_policy','old');
    INSERT INTO source VALUES('ok','{}'),('no','{}'),('partial','{}');
    INSERT INTO v8_results VALUES('ok','MATCHED','1','keep','date'),('no','REVIEW',NULL,'review','date');
    INSERT INTO v8_decisions VALUES('ok','1','detail','{}','date'),('no','2','detail','{}','date'),('partial','3','summary','{}','date');
    INSERT INTO v81_alternatives VALUES('no','2','OTHER_BRAND','{}','date');
    INSERT INTO pilot_done VALUES('ok','date'),('no','date');
    INSERT INTO search_done VALUES('ok',1,'[]'),('no',1,'[]');
    INSERT INTO pilot_searches VALUES('ok','title'),('no','title'),('partial','title');
    INSERT INTO details VALUES('1','{}','date'),('2','{}','date');
    ''')


class CatalogStateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.db=sqlite3.connect(self.root/'old.sqlite');self.db.execute('PRAGMA journal_mode=WAL');fixture(self.db);c.setup(self.db)
    def tearDown(self):self.db.close();self.tmp.cleanup()
    def test_selective_rematch_and_resume(self):
        old=list(self.db.execute("SELECT * FROM v8_results WHERE url='ok'"))
        self.assertEqual(c.prepare(self.db,'old','new','unmatched'),1)
        self.assertEqual(list(self.db.execute('SELECT * FROM v8_results')),old)
        self.assertEqual(c.policy_for(self.db,'ok'),'old')
        self.assertEqual(set(x[0] for x in self.db.execute('SELECT url FROM v88_rematch_queue')),{'no','partial'})
        self.assertEqual(self.db.execute('SELECT count(*) FROM pilot_searches').fetchone()[0],3)
        self.assertEqual(self.db.execute('SELECT count(*) FROM details').fetchone()[0],2)
        self.assertEqual(self.db.execute('SELECT count(*) FROM v88_history').fetchone()[0],2)
        with self.db:
            self.db.execute("INSERT INTO v8_results VALUES('no','REVIEW',NULL,'updated','newdate')");c.complete(self.db,'no','new')
        self.assertEqual(c.prepare(self.db,'new','new','unmatched'),0)
        self.assertEqual(c.policy_for(self.db,'no'),'new')
        self.assertEqual(c.prepare(self.db,'new','new','all'),1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM v8_results').fetchone()[0],1)
    def test_adopt_wal_and_idempotence(self):
        target=self.root/'catalog.sqlite'
        self.assertTrue(c.adopt_database(self.root/'old.sqlite',target))
        self.assertFalse(c.adopt_database(self.root/'old.sqlite',target))
        with sqlite3.connect(target) as dst:
            self.assertEqual(dst.execute('SELECT count(*) FROM v8_results').fetchone()[0],2)
            c.prepare(dst,'old','new','unmatched')
        self.assertEqual(self.db.execute('SELECT count(*) FROM v8_results').fetchone()[0],2)
    def test_refuse_upgrade_without_mode(self):
        with self.assertRaises(ValueError):c.prepare(self.db,'old','new')
        self.assertEqual(self.db.execute('SELECT count(*) FROM v8_results').fetchone()[0],2)
    def test_missing_search_rolls_back(self):
        with self.db:self.db.execute("DELETE FROM pilot_searches WHERE url='no'")
        with self.assertRaises(ValueError):c.prepare(self.db,'old','new','unmatched')
        self.assertEqual(self.db.execute('SELECT count(*) FROM v8_results').fetchone()[0],2)
        self.assertEqual(self.db.execute('SELECT count(*) FROM v88_history').fetchone()[0],0)
    def test_backup(self):
        path=c.backup_database(self.db,self.root/'old.sqlite')
        with sqlite3.connect(path) as db:self.assertEqual(db.execute('SELECT count(*) FROM v8_results').fetchone()[0],2)
