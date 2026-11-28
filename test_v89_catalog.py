import json,sqlite3,unittest
import catalog_state as cs
from v89_scope import recent_changes

class RecentCatalogTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
        self.db.executescript('''CREATE TABLE config(k PRIMARY KEY,v);CREATE TABLE source(url PRIMARY KEY,body);CREATE TABLE v8_results(url PRIMARY KEY,status,pid,reason,at);CREATE TABLE v8_decisions(url,pid,stage,result,at);CREATE TABLE v81_alternatives(url,pid,kind,result,at);CREATE TABLE pilot_done(url PRIMARY KEY,at);CREATE TABLE search_done(url PRIMARY KEY,truncated,notes);CREATE TABLE pilot_searches(url,method);CREATE TABLE details(pid PRIMARY KEY,body,at);''')
        cs.setup(self.db)
        with self.db:
            self.db.execute("INSERT INTO config VALUES('v8_policy','v88')")
            for i in range(1,5):
                url=str(i);self.db.execute('INSERT INTO source VALUES(?,?)',(url,json.dumps({'title':url})))
                self.db.execute('INSERT INTO v8_results VALUES(?,?,?,?,?)',(url,'MATCHED' if i in (1,3) else 'REVIEW','9' if i in (1,3) else None,'old','old'))
                self.db.execute('INSERT INTO v8_decisions VALUES(?,?,?,?,?)',(url,'9','detail','{}','old'))
                self.db.execute('INSERT INTO v81_alternatives VALUES(?,?,?,?,?)',(url,'9','RELATED_VERSION','{}','old'))
                self.db.execute('INSERT INTO pilot_done VALUES(?,?)',(url,'old'))
                self.db.execute('INSERT INTO search_done VALUES(?,?,?)',(url,1,'[]'))
                self.db.execute('INSERT INTO pilot_searches VALUES(?,?)',(url,'title'))
            self.db.execute("INSERT INTO details VALUES('9','{}','old')")
    def tearDown(self):self.db.close()
    def test_scoped_upgrade_and_resume(self):
        first=[tuple(r) for r in self.db.execute("SELECT * FROM v8_results WHERE url IN ('1','2') ORDER BY url")]
        self.assertEqual(cs.prepare(self.db,'v88','v89','all',recent_count=2),2)
        self.assertEqual([tuple(r) for r in self.db.execute('SELECT * FROM v8_results ORDER BY url')],first)
        self.assertEqual([r[0] for r in self.db.execute('SELECT url FROM v88_rematch_queue ORDER BY url')],['3','4'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM pilot_searches').fetchone()[0],4)
        self.assertEqual(self.db.execute('SELECT count(*) FROM details').fetchone()[0],1)
        with self.db:
            self.db.execute("INSERT INTO v8_results VALUES('3','REVIEW',NULL,'new','new')");cs.complete(self.db,'3','v89')
        self.assertEqual(cs.prepare(self.db,'v89','v89','all',recent_count=2),0)
        self.assertEqual([r[0] for r in self.db.execute('SELECT url FROM v88_rematch_queue')],['4'])
        with self.db:
            self.db.execute("INSERT INTO v8_results VALUES('4','MATCHED','9','new','new')");cs.complete(self.db,'4','v89')
        self.assertEqual(cs.prepare(self.db,'v89','v89','all',recent_count=2),0)
        self.assertEqual(cs.policy_for(self.db,'1'),'v88');self.assertEqual(cs.policy_for(self.db,'3'),'v89')
        self.assertEqual([r[8] for r in recent_changes(self.db,'v89')],['LOST_MATCH','NEW_MATCH'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM v88_history').fetchone()[0],2)
    def test_invalid_scope_rollback(self):
        with self.db:self.db.execute("DELETE FROM pilot_searches WHERE url='4'")
        with self.assertRaises(ValueError):cs.prepare(self.db,'v88','v89','all',recent_count=2)
        self.assertEqual(self.db.execute('SELECT count(*) FROM v8_results').fetchone()[0],4)
        self.assertEqual(self.db.execute("SELECT v FROM config WHERE k='v8_policy'").fetchone()[0],'v88')
        self.assertEqual(self.db.execute('SELECT count(*) FROM v88_history').fetchone()[0],0)
