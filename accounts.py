"""Email-bound family access. One-time links never appear in request URLs."""
import hashlib
import hmac
import os
import re
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
import jobs
from jobs import Fault

SCHEMA="""
CREATE TABLE IF NOT EXISTS members(email TEXT PRIMARY KEY, hash TEXT, role TEXT NOT NULL, enabled INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS links(token TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS notices(at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS identities(digest TEXT PRIMARY KEY,email TEXT);
CREATE TABLE IF NOT EXISTS workspace(email TEXT PRIMARY KEY, revision INTEGER, data TEXT);
CREATE TABLE IF NOT EXISTS speech_usage(period TEXT PRIMARY KEY, used INTEGER);
"""
TABLES=("members","links","notices","identities","workspace","speech_usage")


def setting(key):
    path=os.getenv(key+"_FILE")
    return (Path(path).read_text() if path else os.getenv(key,"")).strip()


def email(value):
    if not isinstance(value,str) or len(value)>254 or not re.fullmatch(
        r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,63}",value.strip()):
        raise Fault("invalid")
    return value.strip().lower()


def owner():
    address=setting("STUDIO_OWNER_EMAIL")
    return email(address) if address else ""


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def derive(password,salt):
    return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=32768,r=8,p=3,
                          maxmem=67108864,dklen=32).hex()


def authenticate(db,data):
    user=email(data.get("email"))
    row=db.execute("SELECT hash FROM members WHERE email=? AND enabled=1",(user,)).fetchone()
    stored=(row and row[0]) or "00"*48
    valid=hmac.compare_digest(derive(data["password"],stored[:32]),stored[32:])
    return user if valid and row and row[0] else None


def current(key):
    if not key:
        return None
    if not owner():
        return ""
    with jobs.db() as db:
        row=db.execute("SELECT i.email FROM identities i JOIN members m ON i.email=m.email "
                       "WHERE digest=? AND enabled=1",(key,)).fetchone()
        return row[0] if row else None


def role(user):
    if user is None or not owner():
        return None
    return "owner" if user==owner() else "family"


def mail(address,url):
    msg=EmailMessage()
    msg["From"]=email(setting("STUDIO_MAIL_FROM"))
    msg["To"]=address
    msg["Subject"]="استوديو الدروس | رابط خاص"
    msg.set_content("لإعداد كلمة المرور أو تغييرها، افتحي الرابط خلال ٣٠ دقيقة.\n"+url+
                    "\nإذا لم تطلبي هذا الرابط، تجاهلي الرسالة.")
    with smtplib.SMTP_SSL(setting("STUDIO_MAIL_HOST"),465,context=ssl.create_default_context(),timeout=12) as client:
        client.login(setting("STUDIO_MAIL_USER"),setting("STUDIO_MAIL_PASSWORD"))
        client.send_message(msg)


def issue(address,origin,actor=None):
    target=email(address)
    main=owner()
    if not main or (actor is not None and actor!=main):
        raise Fault("denied",403)
    invite=actor is not None
    if invite and target==main:
        raise Fault("invalid")
    code=secrets.token_urlsafe(32)
    with jobs.db() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM notices WHERE at<unixepoch()-900")
        if db.execute("SELECT count(*) FROM notices").fetchone()[0]>=10:
            raise Fault("busy",429)
        db.execute("INSERT INTO notices VALUES(unixepoch())")
        existing=db.execute("SELECT enabled FROM members WHERE email=?",(target,)).fetchone()
        if invite:
            if existing and existing[0]:
                raise Fault("invalid",409)
            if db.execute("SELECT count(*) FROM members WHERE enabled=1").fetchone()[0]>=20:
                raise Fault("busy",429)
            db.execute("INSERT OR REPLACE INTO members VALUES(?,NULL,'family',1)",(target,))
        elif target==main:
            db.execute("INSERT OR IGNORE INTO members VALUES(?,NULL,'owner',1)",(target,))
        elif not existing or not existing[0]:
            return
        db.execute("INSERT OR REPLACE INTO links VALUES(?,?,unixepoch()+1800)",(digest(code),target))
    try:
        mail(target,origin+"/#setup="+code)
    except Exception:
        with jobs.db() as db:
            db.execute("DELETE FROM links WHERE token=?",(digest(code),))
            if invite:
                db.execute("UPDATE members SET enabled=0 WHERE email=? AND hash IS NULL",(target,))
        raise Fault("mail",503) from None


def invalidate(db,target):
    db.execute("DELETE FROM sessions WHERE digest IN (SELECT digest FROM identities WHERE email=?)",(target,))
    db.execute("DELETE FROM identities WHERE email=?",(target,))
    db.execute("DELETE FROM links WHERE email=?",(target,))


def redeem(data):
    target=email(data.get("email"))
    pwd=data.get("password")
    if not isinstance(pwd,str) or not 12<=len(pwd)<=256:
        raise Fault("weak")
    token=data.get("token")
    if not isinstance(token,str) or len(token)!=43:
        raise Fault("expired")
    with jobs.db() as db:
        db.execute("BEGIN IMMEDIATE")
        user=db.execute("SELECT m.email FROM links l JOIN members m ON l.email=m.email "
            "WHERE token=? AND m.email=? AND expires>unixepoch() AND m.enabled=1",
            (digest(token),target)).fetchone()
        if not user or not owner():
            raise Fault("expired")
        salt=secrets.token_hex(16)
        db.execute("UPDATE members SET hash=? WHERE email=?",(salt+derive(pwd,salt),target))
        invalidate(db,target)


def revoke(actor,address):
    target=email(address)
    if not owner() or actor!=owner() or target==actor:
        raise Fault("denied",403)
    with jobs.db() as db:
        db.execute("UPDATE members SET enabled=0,hash=NULL WHERE email=? AND role='family'",(target,))
        invalidate(db,target)
