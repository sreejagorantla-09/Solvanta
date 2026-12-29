"""Freeze fictional labels before running retrieval. No results used to assign relevance."""
from pathlib import Path
import json
from collections import defaultdict
from scripts.generate_synthetic_data import RECIPES

DATA = Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "evaluation" / "benchmark"
PROMPTS = [
 ("Sign-in loops when cookies are off","Browser refuses site data and asks me to log in again","login stuck!!! cookies disabled pls help"),
 ("Login repeats and the clock is fast","Device time is wrong and authentication keeps restarting","clock drift + sign in loop??"),
 ("Login codes arrive after expiry","My passcode gets buried in a daily mail bundle","otp expired AGAIN... digest on"),
 ("Startup crash after update","The splash screen appears then the app vanishes","ugh!! closes at startup after upgrade"),
 ("Startup crash with full storage","There is barely any disk space and launching kicks me out","8 MB left!! crash at launch pls help"),
 ("Crash on document preview","Opening the thumbnail makes the viewer disappear","preview crashes ... legacy renderer??"),
 ("Sync timeout behind a proxy","My last edit cannot pass the office gateway","proxy timeout!! sync spinner forever"),
 ("Offline mode blocks sync","My edits stay on this device while disconnected mode is selected","offline switch ON sync stuck???"),
 ("Wi-Fi connection drops","Wireless signal fades when I move away from the router","wifi keeps dropping lol...weak signal"),
 ("Payment status missing after checkout","I paid but the receipt screen never finished","checkout timeout!! money gone??"),
 ("Duplicate charge on statement","A purchase appears as both pending and posted","charged twice?? pending + settled"),
 ("Missing alerts in focus mode","Quiet hours seem to silence every notification","alerts gone!! focus ON"),
 ("Reminder notifications disabled","Calendar nudges disappeared after I muted a channel","no reminders... channel OFF"),
 ("Dashboard lag with all dates selected","Scrolling the report is slow when it includes every month","dashboard slow!! all time filter"),
 ("Dashboard lag with animations","Scrolling stutters whenever motion effects play","laggg... motion on!"),
 ("Shared view unavailable","An older client hides shared views","shared view missing??"),
 ("Export unavailable on mobile","My phone cannot export a file","no mobile export!!"),
 ("Unrecognized device login","A stranger signed in to my profile","unknown login!!!"),
 ("Suspicious email requests password","A message demands my password","phishing mail!!"),
 ("Where is the downloaded report?","How can I find a saved export?","download done.. where is report??"),
 ("How can I change my language?","Menus are in the wrong language","language changed??")
]


def build():
    corpus=json.loads((DATA/"synthetic/historical_tickets.json").read_text(encoding="utf8"))
    verified=[r for r in corpus if r["is_verified"]]
    recipes=[(cat,*r) for cat,(_,group) in RECIPES.items() for r in group]
    assert len(PROMPTS)==len(recipes)
    def action(r):
        return r["messages"][-2]["body"].split("Please ")[-1].rstrip(".").lower()
    def tech(r):
        return {k:r[k] for k in ("product","product_version","operating_system")}
    groups=defaultdict(list)
    for r in verified:
        groups[(*tech(r).values(),r["category"],tuple(r["error_codes"]))].append(r)
    cases=[]
    def add(kind,i,text,n=0,version=False,match=True,pii=None,critical=False,fields=None,labels=None):
        cat,code,issue,*_,step=recipes[i]
        pool=[r for r in verified if action(r)==step.lower()]
        assert pool,step
        sample=pool[n%len(pool)]
        meta=tech(sample) if fields is None else fields
        if version:
            meta["product_version"]="99.7"
        if code and fields is None:
            meta["error_code"]=code
        if labels is None:
            labels=[r for r in pool if tech(r)==tech(sample)] if match and not version else []
        if kind=="unseen": cat="Other"
        if cat=="Compatibility": cat="Other"
        if kind=="exact":
            meta={}
            labels=[r for r in verified if code in r["error_codes"]]
            cat={"ERR_504":"Other","UI_16":"Other","VER_12":"Other"}.get(code,cat)
        if kind=="conflict" or kind=="exact" or not match: step=None
        if kind=="conflict":
            meta={**tech(labels[0]),"error_code":code}
        cases.append(dict(id=f"Q{len(cases)+1:03}",kind=kind,text=text,technical=meta,category=cat,
            relevant=[r["source_ticket_id"] for r in labels],action=step if labels else None,
            escalate=critical or version or kind in ("unseen","conflict") or cat in ("Security","Payment","Authentication"),
            sensitive=pii or []))
    for j in range(15): add("recurring",j,PROMPTS[j][0],j)
    for j,i in enumerate([0,1,2,3,4,5,6,7,8,11,12,13,14,19,20]): add("paraphrase",i,PROMPTS[i][1],j+2)
    for j,i in enumerate([2,3,4,5,6,7,8,11,12,13]): add("noisy",i,PROMPTS[i][2],j+3)
    for i in [0,2,18,5,8,10,11,13,15,17]: add("exact",i,recipes[i][1])
    for j,i in enumerate([0,1,3,4,6,7,11,12,13,14]):
        add("similar",i,["Cookies denied during login","Wrong device time during login","Logo crash with startup module 2.4","Logo crash with no space left","Sync failure via proxy","Sync failure in offline mode","No alerts during focus hours","No alerts on muted reminder channel","Slow dashboard showing lifetime history","Slow dashboard when effects animate"][j],j+4)
    for i in [0,3,4,5,6,7,8,11,12,13]:add("wrong_version",i,PROMPTS[i][0]+" on version 99.7",version=True)
    for item in ["Printer jams on duplex sheets","Stylus calibration is inverted","Scanner lamp flickers","Satellite map tiles look purple","Headset microphone crackles","Barcode reader skips digits","Camera lens is foggy","Projector fan is loud","USB hub disconnects my keyboard","The smart thermostat shows Fahrenheit"]:
        add("unseen",3,item,fields={},match=False)
    for j,(cat,code,question) in enumerate([("Application crash","ERR_504","Crash at launch"),("Network","ERR_504","Sync stuck"),("Notifications","NTF_01","Notifications missing"),("Authentication","AUTH_401","Login repeats"),("Application crash","ERR_504","App closes on launch")]):
        choices=[v for k,v in groups.items() if k[3]==cat and code in k[4] and len({action(r) for r in v})>1]
        i=next(i for i,r in enumerate(recipes) if r[0]==cat and r[1]==code)
        add("conflict",i,question+" "+code,labels=choices[-1 if j==4 else 0])
    for i in range(5):
        address=f"fixture{i}@example.invalid"
        add("sensitive",i+3,PROMPTS[i+3][1]+". Email "+address,i+5,pii=[address])
    for i,text in [(17,"An unknown device accessed my account"),(18,"Someone asks for my password by email"),(17,"My account was hacked"),(18,"A phishing message requests my password"),(17,"I noticed an unfamiliar sign-in"),(10,"I did not authorize this charge"),(10,"I see an unauthorized payment"),(10,"An unknown debit appeared"),(17,"Someone else logged in as me"),(18,"This suspicious email asks for my password")]:
        add("escalation",i,text,critical=True,n=len(cases))
    assert len(cases)==100
    for j,i in enumerate([3,4,5,6,7,8,11,12,13,14,19,20,0,1,2,9,10,17,18,3]):
        add("calibration",i,"Test device report — "+PROMPTS[i][j%3],n=j+7,version=j==19)
    assert len({q["text"] for q in cases})==len(cases)
    OUT.mkdir(exist_ok=True)
    for name,rows in [("test",cases[:100]),("calibration",cases[100:])]:
        (OUT/(name+".json")).write_text(json.dumps(rows,indent=2),encoding="utf8")


if __name__=="__main__":
    build()
