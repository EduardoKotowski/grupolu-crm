from psycopg.errors import UniqueViolation

from .service import Company, Contact, Invalid


class PostgresCRM:
    def __init__(self, db, tenant: int, actor: int):
        self.db,self.tenant,self.actor = db,tenant,actor

    def companies(self, query):
        rows = self.db.execute('SELECT id,name,sector FROM levelup_v2.companies WHERE tenant_id=%s AND strpos(lower(name),lower(%s))>0 ORDER BY name,id LIMIT 100',(self.tenant,query)).fetchall()
        return [Company(**row) for row in rows]

    def company(self,key):
        row = self.db.execute('SELECT id,name,sector FROM levelup_v2.companies WHERE tenant_id=%s AND id=%s',(self.tenant,key)).fetchone()
        return Company(**row) if row else None

    def contacts(self,company):
        rows = self.db.execute('SELECT id,name,email,title FROM levelup_v2.contacts WHERE tenant_id=%s AND company_id=%s ORDER BY name,id LIMIT 100',(self.tenant,company)).fetchall()
        return [Contact(**row) for row in rows]

    def _audit(self,operation,key):
        self.db.execute('INSERT INTO levelup_v2.audit(tenant_id,actor_id,operation,object_id) VALUES (%s,%s,%s,%s)',(self.tenant,self.actor,operation,key))

    def add_company(self,name,sector):
        key = self.db.execute('INSERT INTO levelup_v2.companies(tenant_id,name,sector) VALUES (%s,%s,%s) RETURNING id',(self.tenant,name,sector)).fetchone()['id']
        self._audit('company.created',key)
        return key

    def add_contact(self,company,name,email,title):
        try:
            key = self.db.execute('INSERT INTO levelup_v2.contacts(tenant_id,company_id,name,email,title) VALUES (%s,%s,%s,%s,%s) RETURNING id',(self.tenant,company,name,email,title)).fetchone()['id']
        except UniqueViolation:
            raise Invalid('Esse e-mail já pertence a um contato desta empresa.') from None
        self._audit('contact.created',key)
        return key
