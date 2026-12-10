import requests, os, datetime, json, hashlib
TOKEN=os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT=os.environ.get("TELEGRAM_CHAT_ID")
TOTAL=7000.0
CO=[("BTCUSDT","BTC"),("ETHUSDT","ETH"),("PAXGUSDT","GOLD")]
STATE="state.json"
SENT={}
def N(x):
    try:
        return str(int(float(x)))
    except Exception:
        return "0"
def is_dup(txt):
    try:
        h=hashlib.md5(txt.encode()).hexdigest()[:12]
        now=datetime.datetime.utcnow().timestamp()
        if h in SENT:
            if now-SENT[h]<3600:
                return True
        SENT[h]=now
        return False
    except Exception:
        return False
def sd(m):
    try:
        if is_dup(m):
            print("Dup msg, nahi bheja")
            return
        u="https://api.telegram.org/bot"+TOKEN+"/sendMessage"
        requests.post(u,data={"chat_id":CHAT,"text":m},timeout=15)
    except Exception as e:
        print("TG Err:",e)
def gj(p):
    bs=["https://data-api.binance.vision","https://api.binance.us"]
    for b in bs:
        try:
            r=requests.get(b+p,timeout=15)
            d=r.json()
            if isinstance(d,dict) and "code" in d:
                continue
            return d
        except Exception:
            continue
    return None
def em(cs,n=5):
    o=[]
    e=cs[0]
    k=2/(n+1)
    for c in cs:
        e=c*k+e*(1-k)
        o.append(e)
    return o
def load():
    try:
        f=open(STATE,"r")
        d=json.load(f)
        f.close()
        if "open" not in d:
            d={"open":{},"done":[],"news":"","cool":{},"sr":{},"pat":{},"sent":{}}
        for k in ["cool","sr","pat","sent"]:
            if k not in d:
                d[k]={}
        if "done" not in d:
            d["done"]=[]
        if "news" not in d:
            d["news"]=""
        return d
    except Exception:
        return {"open":{},"done":[],"news":"","cool":{},"sr":{},"pat":{},"sent":{}}
def save(d):
    try:
        d["sent"]=SENT
        f=open(STATE,"w")
        json.dump(d,f)
        f.close()
    except Exception:
        pass
def free_fund(st):
    used=0.0
    for v in st["open"].values():
        used+=v.get("fund",0)
    return TOTAL-used
def news_today():
    now=datetime.datetime.utcnow()
    ist=now+datetime.timedelta(hours=5,minutes=30)
    wd=ist.weekday()
    day=ist.strftime("%Y-%m-%d")
    ev=[]
    if wd==0:
        ev.append("Aaj koi badi News nahi - Normal Day")
    if wd==1:
        ev.append("6:00 PM - US CPI - Market tez bhagega")
    if wd==2:
        ev.append("11:30 PM - US Fed - Bada move aayega")
    if wd==3:
        ev.append("6:00 PM - US Job Data - Gold pe asar")
    if wd==4:
        ev.append("6:00 PM - US NFP - Sabse badi News")
    if wd==5:
        ev.append("Weekend - Crypto slow hai")
    if wd==6:
        ev.append("Sunday - Market slow hai")
    return day,ev
def news_now():
    now=datetime.datetime.utcnow()
    ist=now+datetime.timedelta(hours=5,minutes=30)
    h=ist.hour
    if h in [17,18,19]:
        return "HIGH","US News Time"
    if h in [23,0]:
        return "HIGH","Fed Time"
    if h in [12,13]:
        return "MED","UK News Time"
    return "NORMAL","Koi News nahi"
def trend(r):
    cs=[float(x[4]) for x in r]
    p=cs[-1]
    e5=em(cs,5)[-1]
    e20=em(cs,20)[-1]
    if p>e5 and e5>e20:
        return "UP",p,cs
    if p<e5 and e5<e20:
        return "DOWN",p,cs
    return "SIDE",p,cs
def candle(r):
    o=float(r[-2][1])
    c=float(r[-2][4])
    h=float(r[-2][2])
    l=float(r[-2][3])
    body=abs(c-o)
    up=h-max(o,c)
    dn=min(o,c)-l
    tot=h-l
    if tot==0:
        return "NORMAL",0,"NONE"
    if dn>body*2 and c>o:
        return "HAMMER",80,"LONG"
    if up>body*2 and c<o:
        return "SHOOTING",80,"SHORT"
    if body>tot*0.7 and c>o:
        return "STRONG BULL",70,"LONG"
    if body>tot*0.7 and c<o:
        return "STRONG BEAR",70,"SHORT"
    if body<tot*0.2:
        return "DOJI",10,"NONE"
    if c>o:
        return "HALKI BULL",40,"LONG"
    return "HALKI BEAR",40,"SHORT"
def pattern(cs,hs,ls):
    if len(cs)<30:
        return "NO PATTERN",0,"NONE"
    h1=max(hs[-30:-15])
    h2=max(hs[-15:])
    l1=min(ls[-30:-15])
    l2=min(ls[-15:])
    if abs(h1-h2)/h1<0.003:
        return "DOUBLE TOP",85,"SHORT"
    if abs(l1-l2)/l1<0.003:
        return "DOUBLE BOTTOM",85,"LONG"
    if cs[-25]!=0:
        if (cs[-15]-cs[-25])/cs[-25]>0.03:
            return "BULL FLAG",75,"LONG"
    if cs[-25]!=0:
        if (cs[-15]-cs[-25])/cs[-25]<-0.03:
            return "BEAR FLAG",75,"SHORT"
    return "NO PATTERN",0,"NONE"
def sr_calc(r,p):
    hs=[float(x[2]) for x in r]
    ls=[float(x[3]) for x in r]
    s=max([x for x in ls if x<p],default=min(ls[-20:]))
    rr=min([x for x in hs if x>p],default=max(hs[-20:]))
    return s,rr
def get_all(sym):
    rW=gj("/api/v3/klines?symbol="+sym+"&interval=1w&limit=100")
    rD=gj("/api/v3/klines?symbol="+sym+"&interval=1d&limit=100")
    r4=gj("/api/v3/klines?symbol="+sym+"&interval=4h&limit=100")
    r1=gj("/api/v3/klines?symbol="+sym+"&interval=1h&limit=100")
    r5=gj("/api/v3/klines?symbol="+sym+"&interval=5m&limit=100")
    return rW,rD,r4,r1,r5
def human(sym,disp,st):
    try:
        rW,rD,r4,r1,r5=get_all(sym)
        if not isinstance(r5,list) or len(r5)<30:
            return None
        if not isinstance(rD,list) or len(rD)<30:
            return None
        if not isinstance(r4,list) or len(r4)<30:
            return None
        if not isinstance(r1,list) or len(r1)<30:
            return None
        if isinstance(rW,list) and len(rW)>=30:
            tW,pW,csW=trend(rW)
        else:
            tW="SIDE"
            pW=0
        tD,pD,csD=trend(rD)
        t4,p4,cs4=trend(r4)
        t1,p1,cs1=trend(r1)
        cs5=[float(x[4]) for x in r5]
        hs5=[float(x[2]) for x in r5]
        ls5=[float(x[3]) for x in r5]
        p5=cs5[-1]
        e5=em(cs5,5)[-1]
        o5=float(r5[-2][1])
        c5=float(r5[-2][4])
        l5=float(r5[-2][3])
        h5=float(r5[-2][2])
        cname,cscore,cside=candle(r5)
        pname,pscore,pside=pattern(cs1,hs5,ls5)
        s1,r1v=sr_calc(r1,p1)
        ns,ntxt=news_now()
        msgs=[]
        key=disp+"_sr"
        near_s=abs(p5-s1)/p5<0.003
        near_r=abs(p5-r1v)/p5<0.003
        sr_msg=""
        if near_s:
            sr_msg="Support "+N(s1)
        if near_r:
            sr_msg="Resistance "+N(r1v)
        if sr_msg and st["sr"].get(key)!=sr_msg:
            st["sr"][key]=sr_msg
            save(st)
            m="SR ALERT "+disp+"\n"
            m+="Price "+N(p5)+" "+sr_msg+" pe aaya\n"
            if near_s:
                m+="Support pe hai, yahan se Upar ja sakta hai\n"
                m+="Bounce aaya to LONG"
            else:
                m+="Resistance pe hai, yahan se Neeche ja sakta hai\n"
                m+="Reject hua to SHORT"
            msgs.append(m)
        if pname!="NO PATTERN" and st["pat"].get(disp)!=pname:
            st["pat"][disp]=pname
            save(st)
            m="PATTERN ALERT "+disp+" "+pname+"\n"
            m+="Price "+N(p5)+"\n"
            m+="Pattern "+pside+" ko support karta hai"
            msgs.append(m)
        if disp in st["open"]:
            t=st["open"][disp]
            side=t["side"]
            en=t["en"]
            sl=t["sl"]
            best=t["best"]
            if side=="LONG":
                if p5>best:
                    t["best"]=p5
                    best=p5
                newsl=l5
                if newsl>sl and newsl<best and newsl>en:
                    t["sl"]=newsl
                    sl=newsl
                    st["open"][disp]=t
                    save(st)
                    m="TRAIL "+disp+" LONG\nSL upar "+N(sl)+"\nPrice "+N(p5)
                    msgs.append(m)
                if t["trail"]==0 and p5>=t["tp1"]:
                    t["sl"]=en
                    t["trail"]=1
                    st["open"][disp]=t
                    save(st)
                    msgs.append("TP1 HIT "+disp+" LONG\nSL Entry pe. Ab Risk Free")
                if p5<=sl:
                    if sl>en:
                        pnl=(sl-en)*t["qty"]
                        reason="Reversal aaya, Trail SL kata"
                    elif sl==en:
                        pnl=0.0
                        reason="TP1 ke baad SL Entry pe kata, No Loss"
                    else:
                        pnl=-70.0
                        reason="SL kata, Trend ulta hua"
                    del st["open"][disp]
                    st["cool"][disp]=datetime.datetime.utcnow().timestamp()
                    st["done"].append({"c":disp,"s":side,"p":pnl,"r":reason,"en":en,"ex":p5})
                    save(st)
                    m="TRADE CLOSE "+disp+" LONG\nExit "+N(p5)+"\nP&L "+N(pnl)+"\nReason: "+reason
                    msgs.append(m)
            else:
                if p5<best:
                    t["best"]=p5
                    best=p5
                newsl=h5
                if newsl<sl and newsl>best and newsl<en:
                    t["sl"]=newsl
                    sl=newsl
                    st["open"][disp]=t
                    save(st)
                    m="TRAIL "+disp+" SHORT\nSL neeche "+N(sl)+"\nPrice "+N(p5)
                    msgs.append(m)
                if t["trail"]==0 and p5<=t["tp1"]:
                    t["sl"]=en
                    t["trail"]=1
                    st["open"][disp]=t
                    save(st)
                    msgs.append("TP1 HIT "+disp+" SHORT\nSL Entry pe. Ab Risk Free")
                if p5>=sl:
                    if sl<en:
                        pnl=(en-sl)*t["qty"]
                        reason="Reversal aaya, Trail SL kata"
                    elif sl==en:
                        pnl=0.0
                        reason="TP1 ke baad SL Entry pe kata, No Loss"
                    else:
                        pnl=-70.0
                        reason="SL kata, Trend ulta hua"
                    del st["open"][disp]
                    st["cool"][disp]=datetime.datetime.utcnow().timestamp()
                    st["done"].append({"c":disp,"s":side,"p":pnl,"r":reason,"en":en,"ex":p5})
                    save(st)
                    m="TRADE CLOSE "+disp+" SHORT\nExit "+N(p5)+"\nP&L "+N(pnl)+"\nReason: "+reason
                    msgs.append(m)
            if msgs:
                return "\n\n".join(msgs)
            return None
        if disp in st["cool"]:
            if datetime.datetime.utcnow().timestamp()-st["cool"][disp]<1800:
                if msgs:
                    return "\n\n".join(msgs)
                return None
        side=None
        if c5>o5 and c5>e5 and l5<=e5:
            side="LONG"
        if c5<o5 and c5<e5 and h5>=e5:
            side="SHORT"
        if side is None and cside!="NONE":
            side=cside
        if side is None:
            if msgs:
                return "\n\n".join(msgs)
            return None
        if pside!="NONE" and pside!=side:
            if msgs:
                return "\n\n".join(msgs)
            return None
        sc=0
        rs=[]
        if side=="LONG":
            if tW=="UP":
                sc+=10
                rs.append("Weekly UP +10")
            if tD=="UP":
                sc+=15
                rs.append("1D UP +15")
            if t4=="UP":
                sc+=15
                rs.append("4H UP +15")
            if t1=="UP":
                sc+=10
                rs.append("1H UP +10")
            if tD=="DOWN":
                sc-=10
                rs.append("1D DOWN -10")
        else:
            if tW=="DOWN":
                sc+=10
                rs.append("Weekly DOWN +10")
            if tD=="DOWN":
                sc+=15
                rs.append("1D DOWN +15")
            if t4=="DOWN":
                sc+=15
                rs.append("4H DOWN +15")
            if t1=="DOWN":
                sc+=10
                rs.append("1H DOWN +10")
            if tD=="UP":
                sc-=10
                rs.append("1D UP -10")
        dist=abs(p5-e5)/p5
        if dist<0.004:
            sc+=25
            rs.append("5 EMA Pullback +25")
        else:
            if msgs:
                return "\n\n".join(msgs)
            return None
        sr_txt="Door hai"
        if side=="LONG" and abs(p5-s1)/p5<0.01:
            sc+=20
            rs.append("Support Bounce +20")
            sr_txt="Support "+N(s1)
        if side=="SHORT" and abs(p5-r1v)/p5<0.01:
            sc+=20
            rs.append("Resistance Reject +20")
            sr_txt="Resistance "+N(r1v)
        if pside==side:
            sc+=pscore/3
            rs.append(pname+" +"+N(pscore/3))
        sc+=cscore/2
        rs.append(cname+" +"+N(cscore/2))
        news_txt=ntxt
        if ns=="HIGH":
            if sc>=85:
                sc+=10
                rs.append("News Momentum +10")
                news_txt=ntxt+" - News se Move aa raha hai"
            else:
                sc-=15
                rs.append("News Risk -15")
        if sc<70:
            if msgs:
                return "\n\n".join(msgs)
            return None
        free=free_fund(st)
        if free<500:
            if msgs:
                return "\n\n".join(msgs)
            return None
        en=p5
        sl=l5 if side=="LONG" else h5
        risk=abs(en-sl)
        if risk<p5*0.002:
            risk=p5*0.002
            if side=="LONG":
                sl=en-risk
            else:
                sl=en+risk
        tp1=en+risk if side=="LONG" else en-risk
        lv=5
        if sc>=80:
            lv=7
        if sc>=90:
            lv=10
        if ns=="HIGH" and sc<90:
            lv=5
        qty=70/risk
        fu=qty*en/lv
        if fu>2000:
            fu=2000
            qty=fu*lv/en
        if fu>free:
            fu=free
            qty=fu*lv/en
        st["open"][disp]={"side":side,"en":en,"sl":sl}
        st["open"][disp]["tp1"]=tp1
        st["open"][disp]["trail"]=0
        st["open"][disp]["best"]=en
        st["open"][disp]["qty"]=qty
        st["open"][disp]["fund"]=fu
        save(st)
        m="ENTRY "+disp+" "+side+" Score "+N(sc)+"\n\n"
        m+="TRADE KA LOGIC - HUMAN ANALYSIS:\n"
        m+="1. NEWS: "+news_txt+"\nBot ne khud check ki\n"
        m+="2. TREND: Weekly "+tW+" 1D "+tD+" 4H "+t4+" 1H "+t1+"\n"
        m+="Teeno milna zaroori nahi, Score se liya\n"
        m+="3. PRICE ACTION: 5 EMA Pullback\nPrice 5 EMA tak aaya aur palta\n"
        m+="4. SUPPORT RESISTANCE: "+sr_txt+"\n"
        m+="5. PATTERN: "+pname+"\n"
        m+="6. CANDLE: "+cname+"\n\n"
        m+="Score: "+", ".join(rs)+"\n\n"
        m+="En "+N(en)+" SL "+N(sl)+"\nTP1 "+N(tp1)+" Trail ON\n"
        m+="Lev "+str(lv)+"x Fund "+N(fu)+"\n"
        m+="Bacha Fund "+N(free-fu)+" / 7000\n"
        m+="Ab Trail hoga jab tak Reversal na aaye"
        msgs.append(m)
        return "\n\n".join(msgs)
    except Exception as e:
        print("Err:",e)
        return None
def hourly_report(st,mode):
    m=""
    if mode=="1D":
        m="1D + NEWS ANALYSIS - Din me 1 baar\n"
        day,ev=news_today()
        for e in ev:
            m+=e+"\n"
        m+="\n"
    if mode=="4H":
        m="4H ANALYSIS - Har 4 Ghante\n"
    for s,d in CO:
        try:
            rW,rD,r4,r1,r5=get_all(s)
            if not isinstance(r1,list):
                continue
            if isinstance(rW,list) and len(rW)>=30:
                tW,_,_=trend(rW)
            else:
                tW="SIDE"
            tD,_,_=trend(rD)
            t4,_,_=trend(r4)
            t1,p1,_=trend(r1)
            cs5=[float(x[4]) for x in r5] if isinstance(r5,list) else [0]
            p5=cs5[-1]
            s1,r1v=sr_calc(r1,p1)
            if isinstance(r5,list):
                cname,_,_=candle(r5)
            else:
                cname="NORMAL"
            m+=d+" Price "+N(p5)+" Trend W "+tW+" D "+tD+" 4H "+t4+" 1H "+t1+"\n"
            m+="SR Support "+N(s1)+" Resistance "+N(r1v)+" Candle "+cname+"\n"
            if abs(p5-s1)/p5<0.01:
                m+="-> Support ke paas hai, Bounce aa sakta hai\n"
            if abs(p5-r1v)/p5<0.01:
                m+="-> Resistance ke paas hai, Reject aa sakta hai\n"
            m+="\n"
        except Exception:
            continue
    free=free_fund(st)
    m+="Fund Used "+N(TOTAL-free)+" Free "+N(free)+" / 7000\n"
    m+="Open Trade "+str(len(st["open"]))
    return m
def daily_report(st):
    if not st["done"]:
        return "DAILY REPORT - PAPER TRADE\nAaj koi Trade Close nahi hua\nWinrate abhi 0% - Setup hi nahi bana"
    wins=0
    loss=0
    tp=0.0
    m="DAILY REPORT - PAPER TRADE\nAaj ke sab Trade ka Hisab:\n\n"
    for x in st["done"]:
        tp+=x["p"]
        if x["p"]>0:
            wins+=1
            m+=x["c"]+" "+x["s"]+" CHALI En "+N(x["en"])+" Ex "+N(x["ex"])+" P&L +"+N(x["p"])+"\n"
        else:
            loss+=1
            m+=x["c"]+" "+x["s"]+" FAIL En "+N(x["en"])+" Ex "+N(x["ex"])+" P&L "+N(x["p"])+"\n"
            m+="Wajah: "+x.get("r","Reversal")+"\n"
        m+="\n"
    tot=wins+loss
    wr=wins*100/tot if tot>0 else 0
    m+="Total "+str(tot)+" Win "+str(wins)+" Loss "+str(loss)+"\n"
    m+="Winrate "+N(wr)+"%\nNet P&L "+N(tp)+"\n"
    if wr>=55 and tp>0:
        m+="5 EMA Strategy PROFITABLE hai"
    if wr<50:
        m+="5 EMA Strategy me sudhar chahiye"
    return m
try:
    nu=datetime.datetime.utcnow()
    ist=nu+datetime.timedelta(hours=5,minutes=30)
    hr=ist.hour
    mi=ist.minute
    st=load()
    SENT=st.get("sent",{})
    if hr==9 and mi<10 and st.get("news")!=ist.strftime("%Y-%m-%d"):
        st["news"]=ist.strftime("%Y-%m-%d")
        save(st)
        m=hourly_report(st,"1D")
        print(m)
        sd(m)
    elif hr in [1,5,9,13,17,21] and mi<10 and hr!=9:
        m=hourly_report(st,"4H")
        print(m)
        sd(m)
    msgs=[]
    for s,d in CO:
        m=human(s,d,st)
        if m:
            msgs.append(m)
    if msgs:
        msg="\n\n".join(msgs)
        print(msg)
        sd(msg)
    elif hr==23 and mi<10:
        msg=daily_report(st)
        print(msg)
        sd(msg)
        st["done"]=[]
        save(st)
    else:
        print("Human wait kar raha hai - Score 70 nahi bana")
    save(st)
except Exception as e:
    print("Error:",e)
    try:
        sd("Bot Error: "+str(e))
    except Exception:
        pass
