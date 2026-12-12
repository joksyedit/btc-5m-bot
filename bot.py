import requests, os, datetime, json, hashlib
TOKEN=os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT=os.environ.get("TELEGRAM_CHAT_ID")
TOTAL=7000.0
TOTAL_NIFTY=7000.0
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
def gj_yahoo(sym, interval, range_):
    try:
        url="https://query1.finance.yahoo.com/v8/finance/chart/"+sym+"?range="+range_+"&interval="+interval
        r=requests.get(url,headers={"User-Agent":"Mozilla/5.0"},timeout=15)
        d=r.json()
        res=d["chart"]["result"][0]
        ts=res["timestamp"]
        q=res["indicators"]["quote"][0]
        out=[]
        for i in range(len(ts)):
            if q["close"][i] is None:
                continue
            out.append([ts[i], q["open"][i], q["high"][i], q["low"][i], q["close"][i], q["volume"][i]])
        return out
    except Exception:
        return None
def get_live_premium(strike, opt_type):
    try:
        s=requests.Session()
        s.headers.update({"User-Agent":"Mozilla/5.0","Accept":"application/json","Accept-Language":"en-US,en;q=0.9"})
        s.get("https://www.nseindia.com",timeout=10)
        url="https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY"
        r=s.get(url,timeout=15)
        d=r.json()
        for row in d["records"]["data"]:
            if row.get("strikePrice")==strike:
                side=row.get(opt_type)
                if side:
                    prem=float(side["lastPrice"])
                    iv=float(side.get("impliedVolatility",0))
                    oi=int(side.get("openInterest",0))
                    return prem, iv, oi
        return None, 0, 0
    except Exception as e:
        print("Premium Error:",e)
        return None, 0, 0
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
        for k in ["cool","sr","pat","sent","nifty_open"]:
            if k not in d:
                d[k]={}
        if "done" not in d:
            d["done"]=[]
        if "nifty_done" not in d:
            d["nifty_done"]=[]
        if "nifty_open" not in d:
            d["nifty_open"]={}
        if "news" not in d:
            d["news"]=""
        return d
    except Exception:
        return {"open":{},"done":[],"news":"","cool":{},"sr":{},"pat":{},"sent":{},"nifty_open":{},"nifty_done":[]}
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
def free_nifty(st):
    used=0.0
    if st.get("nifty_open"):
        used=st["nifty_open"].get("fund",0)
    return TOTAL_NIFTY-used
def news_now():
    try:
        r=requests.get("https://cryptopanic.com/api/v1/posts/?auth_token=demo&public=true&currencies=BTC,ETH",timeout=10)
        d=r.json()
        if "results" in d and len(d["results"])>0:
            t=d["results"][0]["title"][:80]
            return "HIGH","News: "+t
    except Exception:
        pass
    now=datetime.datetime.utcnow()
    ist=now+datetime.timedelta(hours=5,minutes=30)
    h=ist.hour
    if h in [17,18,19]:
        return "HIGH","US News Time"
    if h in [23,0]:
        return "HIGH","Fed Time"
    if h in [12,13]:
        return "MED","UK News Time"
    return "NORMAL","Koi Badi News nahi"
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
    o=float(r[-2][1]); c=float(r[-2][4]); h=float(r[-2][2]); l=float(r[-2][3])
    body=abs(c-o); up=h-max(o,c); dn=min(o,c)-l; tot=h-l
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
    h1=max(hs[-30:-15]); h2=max(hs[-15:]); l1=min(ls[-30:-15]); l2=min(ls[-15:])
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
    hs=[float(x[2]) for x in r]; ls=[float(x[3]) for x in r]
    s=max([x for x in ls if x<p],default=min(ls[-20:]))
    rr=min([x for x in hs if x>p],default=max(hs[-20:]))
    return s,rr
def nifty_trade(st):
    try:
        now=datetime.datetime.utcnow()+datetime.timedelta(hours=5,minutes=30)
        hr=now.hour; mi=now.minute
        is_open_trade = bool(st.get("nifty_open"))
        # Market band hai to naya entry nahi, par open trade ko 3:30 pe close karna hai
        if not is_open_trade:
            if hr<9 or (hr==9 and mi<15) or hr>15 or (hr==15 and mi>=30):
                return None
        rD=gj_yahoo("^NSEI","1d","100d")
        r1=gj_yahoo("^NSEI","60m","10d")
        r5=gj_yahoo("^NSEI","5m","5d")
        if not isinstance(r5,list) or len(r5)<30:
            return None
        if not isinstance(rD,list) or len(rD)<30:
            return None
        cs5=[float(x[4]) for x in r5]; hs5=[float(x[2]) for x in r5]; ls5=[float(x[3]) for x in r5]
        p5=cs5[-1]; e5=em(cs5,5)[-1]
        o5=float(r5[-2][1]); c5=float(r5[-2][4]); l5=float(r5[-2][3]); h5=float(r5[-2][2])
        cname,cscore,cside=candle(r5)
        pname,pscore,pside=pattern(cs5,hs5,ls5)
        tD,pD,csD=trend(rD)
        t1,p1,cs1=trend(r1)
        if is_open_trade:
            t=st["nifty_open"]
            side=t.get("side","LONG"); en=t.get("en",p5); sl=t.get("sl",p5); prem=t.get("prem",100)
            strike=t.get("strike",int(round(en/50)*50))
            cur_prem_live, _, _ = get_live_premium(strike, "CE" if side=="LONG" else "PE")
            if cur_prem_live is not None and cur_prem_live>0:
                cur_prem=cur_prem_live
            else:
                cur_prem=prem + (p5-en)*0.5 if side=="LONG" else prem + (en-p5)*0.5
            # SL Premium pe check - Strategy ke hisab se
            if cur_prem<=t.get("sl_prem",prem-25):
                pnl=(cur_prem-prem)*75
                reason="Premium SL kata - Strategy SL hit"
                st["nifty_done"].append({"c":"NIFTY","s":side,"p":pnl,"r":reason,"en":en,"ex":p5,"opt":t.get("opt","")})
                st["nifty_open"]={}; save(st)
                return "TRADE CLOSE NIFTY "+t.get("opt","")+"\nEntry Premium "+N(prem)+" Exit Premium "+N(cur_prem)+"\nNifty Exit "+N(p5)+"\nP&L "+N(pnl)+"\nReason: "+reason
            # TP1 Premium pe check
            if t.get("trail",0)==0 and cur_prem>=t.get("tp1_prem",prem+30):
                t["sl"]=en; t["trail"]=1; t["sl_prem"]=prem; st["nifty_open"]=t; save(st)
                return "TP1 HIT NIFTY "+t.get("opt","")+"\nPremium "+N(cur_prem)+"\nSL ab Entry Premium "+N(prem)+" pe. Ab Risk Free"
            # 3:30 pe force close - Market band
            if hr==15 and mi>=30:
                pnl=(cur_prem-prem)*75
                st["nifty_done"].append({"c":"NIFTY","s":side,"p":pnl,"r":"Market band - 3:30 Square Off","en":en,"ex":p5,"opt":t.get("opt","")})
                st["nifty_open"]={}; save(st)
                return "TRADE CLOSE NIFTY "+t.get("opt","")+" - MARKET BAND\nExit Premium "+N(cur_prem)+"\nP&L "+N(pnl)
            return None
        side=None
        if c5>o5 and c5>e5 and l5<=e5:
            side="LONG"
        if c5<o5 and c5<e5 and h5>=e5:
            side="SHORT"
        if side is None and cside!="NONE":
            side=cside
        if side is None:
            return None
        if pside!="NONE" and pside!=side:
            return None
        sc=0; rs=[]
        if side=="LONG":
            if tD=="UP":
                sc+=15; rs.append("1D UP +15")
            if t1=="UP":
                sc+=10; rs.append("1H UP +10")
            if tD=="DOWN":
                sc-=10; rs.append("1D DOWN -10")
        else:
            if tD=="DOWN":
                sc+=15; rs.append("1D DOWN +15")
            if t1=="DOWN":
                sc+=10; rs.append("1H DOWN +10")
            if tD=="UP":
                sc-=10; rs.append("1D UP -10")
        dist=abs(p5-e5)/p5
        if dist<0.004:
            sc+=25; rs.append("5 EMA Pullback +25")
        else:
            return None
        s1,r1v=sr_calc(r1,p1)
        sr_txt="Door hai"
        if side=="LONG" and abs(p5-s1)/p5<0.01:
            sc+=20; rs.append("Support Bounce +20"); sr_txt="Support "+N(s1)
        if side=="SHORT" and abs(p5-r1v)/p5<0.01:
            sc+=20; rs.append("Resistance Reject +20"); sr_txt="Resistance "+N(r1v)
        if pside==side:
            sc+=pscore/3; rs.append(pname+" +"+N(pscore/3))
        sc+=cscore/2; rs.append(cname+" +"+N(cscore/2))
        if sc<70:
            return None
        free=free_nifty(st)
        if free<500:
            return None
        en=p5; sl=l5 if side=="LONG" else h5; risk=abs(en-sl)
        if risk<p5*0.002:
            risk=p5*0.002
            sl=en-risk if side=="LONG" else en+risk
        strike=int(round(en/50)*50)
        opt=str(strike)+" CE" if side=="LONG" else str(strike)+" PE"
        prem_live, iv_live, oi_live = get_live_premium(strike, "CE" if side=="LONG" else "PE")
        if prem_live is None or prem_live<=0:
            print("Live Premium nahi mila, Entry nahi li")
            return None
        prem=prem_live
        sl_prem=prem - risk*0.5
        if sl_prem<5:
            sl_prem=5
        tp1_prem=prem + risk*0.5
        qty=1
        fu=prem*75
        st["nifty_open"]={"side":side,"en":en,"sl":sl,"tp1":en+risk if side=="LONG" else en-risk,"trail":0,"best":en,"qty":qty,"fund":fu,"opt":opt,"prem":prem,"tp1_prem":tp1_prem,"strike":strike,"sl_prem":sl_prem,"iv":iv_live,"oi":oi_live}
        save(st)
        m="ENTRY NIFTY OPTION "+side+" Score "+N(sc)+"\n\n"
        m+="OPTION: "+opt+" BUY\nNifty "+N(en)+" Strike "+N(strike)+"\n"
        m+="Premium LIVE "+N(prem)+" Lot 1 (75 qty) IV "+N(iv_live)+"% OI "+N(oi_live)+"\n"
        m+="SL Premium "+N(sl_prem)+" TP1 Premium "+N(tp1_prem)+"\n"
        m+="SL Nifty "+N(sl)+" TP1 Nifty "+N(en+risk if side=="LONG" else en-risk)+"\n"
        m+="Score: "+", ".join(rs)+"\n"
        m+="Support/Resistance: "+sr_txt+" Candle: "+cname+" Pattern: "+pname+"\n"
        m+="Fund NIFTY Alag 7000, Bacha "+N(free-fu)+" / 7000\n"
        m+="Strategy wahi - 5 EMA Pullback"
        return m
    except Exception as e:
        print("Nifty Error:",e)
        return None
def nifty_daily(st):
    if not st.get("nifty_done"):
        return "NIFTY DAILY REPORT - 3:30 PM\nAaj NIFTY me koi Option Trade Close nahi hua\nSetup hi nahi bana - Score 70 nahi aaya"
    wins=0; loss=0; tp=0.0
    m="NIFTY DAILY REPORT - 3:30 PM - OPTION TRADE\n\n"
    for x in st["nifty_done"]:
        tp+=x["p"]
        if x["p"]>0:
            wins+=1
            m+=x.get("opt","NIFTY")+" CHALI En "+N(x["en"])+" Ex "+N(x["ex"])+" P&L +"+N(x["p"])+"\n"
        else:
            loss+=1
            m+=x.get("opt","NIFTY")+" FAIL En "+N(x["en"])+" Ex "+N(x["ex"])+" P&L "+N(x["p"])+"\nWajah: "+x.get("r","Reversal")+"\n"
        m+="\n"
    tot=wins+loss
    wr=wins*100/tot if tot>0 else 0
    m+="Total "+str(tot)+" Win "+str(wins)+" Loss "+str(loss)+"\nWinrate "+N(wr)+"%\nNet P&L NIFTY "+N(tp)+" / 7000\n"
    if wr>=55 and tp>0:
        m+="NIFTY Strategy PROFITABLE hai"
    if wr<50:
        m+="NIFTY Strategy me sudhar chahiye"
    return m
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
        tD,pD,csD=trend(rD); t4,p4,cs4=trend(r4); t1,p1,cs1=trend(r1)
        cs5=[float(x[4]) for x in r5]; hs5=[float(x[2]) for x in r5]; ls5=[float(x[3]) for x in r5]
        p5=cs5[-1]; e5=em(cs5,5)[-1]
        o5=float(r5[-2][1]); c5=float(r5[-2][4]); l5=float(r5[-2][3]); h5=float(r5[-2][2])
        cname,cscore,cside=candle(r5); pname,pscore,pside=pattern(cs1,hs5,ls5)
        s1,r1v=sr_calc(r1,p1); ns,ntxt=news_now(); msgs=[]
        if disp in st["open"]:
            t=st["open"][disp]; side=t.get("side","LONG")
            if "en" not in t or "sl" not in t:
                del st["open"][disp]; save(st); return None
            en=t["en"]; sl=t["sl"]; best=t.get("best",en)
            if side=="LONG":
                if p5>best:
                    t["best"]=p5; best=p5
                newsl=l5
                if newsl>sl and newsl<best and newsl>en:
                    t["sl"]=newsl; sl=newsl; st["open"][disp]=t; save(st)
                    msgs.append("TRAIL "+disp+" LONG\nSL upar "+N(sl)+"\nPrice "+N(p5))
                if t.get("trail",0)==0 and p5>=t.get("tp1",p5+1):
                    t["sl"]=en; t["trail"]=1; st["open"][disp]=t; save(st)
                    msgs.append("TP1 HIT "+disp+" LONG\nSL Entry pe. Ab Risk Free")
                if p5<=sl:
                    pnl=(sl-en)*t.get("qty",0) if sl>en else (-70.0 if sl<en else 0.0)
                    reason="Reversal aaya, Trail SL kata" if sl>en else ("TP1 ke baad SL Entry pe kata, No Loss" if sl==en else "SL kata, Trend ulta hua")
                    del st["open"][disp]; st["cool"][disp]=datetime.datetime.utcnow().timestamp()
                    st["done"].append({"c":disp,"s":side,"p":pnl,"r":reason,"en":en,"ex":p5}); save(st)
                    msgs.append("TRADE CLOSE "+disp+" LONG\nExit "+N(p5)+"\nP&L "+N(pnl)+"\nReason: "+reason)
            else:
                if p5<best:
                    t["best"]=p5; best=p5
                newsl=h5
                if newsl<sl and newsl>best and newsl<en:
                    t["sl"]=newsl; sl=newsl; st["open"][disp]=t; save(st)
                    msgs.append("TRAIL "+disp+" SHORT\nSL neeche "+N(sl)+"\nPrice "+N(p5))
                if t.get("trail",0)==0 and p5<=t.get("tp1",p5-1):
                    t["sl"]=en; t["trail"]=1; st["open"][disp]=t; save(st)
                    msgs.append("TP1 HIT "+disp+" SHORT\nSL Entry pe. Ab Risk Free")
                if p5>=sl:
                    pnl=(en-sl)*t.get("qty",0) if sl<en else (-70.0 if sl>en else 0.0)
                    reason="Reversal aaya, Trail SL kata" if sl<en else ("TP1 ke baad SL Entry pe kata, No Loss" if sl==en else "SL kata, Trend ulta hua")
                    del st["open"][disp]; st["cool"][disp]=datetime.datetime.utcnow().timestamp()
                    st["done"].append({"c":disp,"s":side,"p":pnl,"r":reason,"en":en,"ex":p5}); save(st)
                    msgs.append("TRADE CLOSE "+disp+" SHORT\nExit "+N(p5)+"\nP&L "+N(pnl)+"\nReason: "+reason)
            if msgs:
                return "\n\n".join(msgs)
            return None
        if disp in st["cool"]:
            if datetime.datetime.utcnow().timestamp()-st["cool"][disp]<1800:
                return None
        side=None
        if c5>o5 and c5>e5 and l5<=e5:
            side="LONG"
        if c5<o5 and c5<e5 and h5>=e5:
            side="SHORT"
        if side is None and cside!="NONE":
            side=cside
        if side is None:
            return None
        if pside!="NONE" and pside!=side:
            return None
        sc=0; rs=[]
        if side=="LONG":
            if tW=="UP":
                sc+=10; rs.append("Weekly UP +10")
            if tD=="UP":
                sc+=15; rs.append("1D UP +15")
            if t4=="UP":
                sc+=15; rs.append("4H UP +15")
            if t1=="UP":
                sc+=10; rs.append("1H UP +10")
            if tD=="DOWN":
                sc-=10; rs.append("1D DOWN -10")
        else:
            if tW=="DOWN":
                sc+=10; rs.append("Weekly DOWN +10")
            if tD=="DOWN":
                sc+=15; rs.append("1D DOWN +15")
            if t4=="DOWN":
                sc+=15; rs.append("4H DOWN +15")
            if t1=="DOWN":
                sc+=10; rs.append("1H DOWN +10")
            if tD=="UP":
                sc-=10; rs.append("1D UP -10")
        dist=abs(p5-e5)/p5
        if dist<0.004:
            sc+=25; rs.append("5 EMA Pullback +25")
        else:
            return None
        sr_txt="Door hai"
        if side=="LONG" and abs(p5-s1)/p5<0.01:
            sc+=20; rs.append("Support Bounce +20"); sr_txt="Support "+N(s1)
        if side=="SHORT" and abs(p5-r1v)/p5<0.01:
            sc+=20; rs.append("Resistance Reject +20"); sr_txt="Resistance "+N(r1v)
        if pside==side:
            sc+=pscore/3; rs.append(pname+" +"+N(pscore/3))
        sc+=cscore/2; rs.append(cname+" +"+N(cscore/2))
        news_txt=ntxt
        if ns=="HIGH":
            if sc>=85:
                sc+=10; rs.append("News Momentum +10"); news_txt=ntxt+" - News se Move aa raha hai"
            else:
                sc-=15; rs.append("News Risk -15")
        if sc>100:
            sc=100
        if sc<70:
            return None
        free=free_fund(st)
        if free<500:
            return None
        en=p5; sl=l5 if side=="LONG" else h5; risk=abs(en-sl)
        if risk<p5*0.002:
            risk=p5*0.002
            sl=en-risk if side=="LONG" else en+risk
        tp1=en+risk if side=="LONG" else en-risk
        lv=5
        if sc>=80:
            lv=7
        if sc>=90:
            lv=10
        if ns=="HIGH" and sc<90:
            lv=5
        qty=70/risk; fu=qty*en/lv
        if fu>2000:
            fu=2000; qty=fu*lv/en
        if fu>free:
            fu=free; qty=fu*lv/en
        st["open"][disp]={"side":side,"en":en,"sl":sl,"tp1":tp1,"trail":0,"best":en,"qty":qty,"fund":fu}
        save(st)
        m="ENTRY "+disp+" "+side+" Score "+N(sc)+"\n\n"
        m+="TRADE KA LOGIC - HUMAN ANALYSIS:\n1. NEWS: "+news_txt+"\n2. TREND: Weekly "+tW+" 1D "+tD+" 4H "+t4+" 1H "+t1+"\n3. PRICE ACTION: 5 EMA Pullback\n4. SUPPORT RESISTANCE: "+sr_txt+"\n5. PATTERN: "+pname+"\n6. CANDLE: "+cname+"\n\nScore: "+", ".join(rs)+"\n\nEn "+N(en)+" SL "+N(sl)+"\nTP1 "+N(tp1)+" Trail ON\nLev "+str(lv)+"x Fund "+N(fu)+"\nBacha Fund "+N(free-fu)+" / 7000\nAb Trail hoga jab tak Reversal na aaye"
        msgs.append(m)
        return "\n\n".join(msgs)
    except Exception as e:
        print("Error:",e)
        return None
def daily_report(st):
    if not st["done"]:
        return "DAILY REPORT - PAPER TRADE\nAaj koi Trade Close nahi hua\nWinrate abhi 0% - Setup hi nahi bana"
    wins=0; loss=0; tp=0.0; m="DAILY REPORT - PAPER TRADE\nAaj ke sab Trade ka Hisab:\n\n"
    for x in st["done"]:
        tp+=x["p"]
        if x["p"]>0:
            wins+=1; m+=x["c"]+" "+x["s"]+" CHALI En "+N(x["en"])+" Ex "+N(x["ex"])+" P&L +"+N(x["p"])+"\n"
        else:
            loss+=1; m+=x["c"]+" "+x["s"]+" FAIL En "+N(x["en"])+" Ex "+N(x["ex"])+" P&L "+N(x["p"])+"\nWajah: "+x.get("r","Reversal")+"\n"
        m+="\n"
    tot=wins+loss; wr=wins*100/tot if tot>0 else 0
    m+="Total "+str(tot)+" Win "+str(wins)+" Loss "+str(loss)+"\nWinrate "+N(wr)+"%\nNet P&L "+N(tp)+"\n"
    if wr>=55 and tp>0:
        m+="5 EMA Strategy PROFITABLE hai"
    if wr<50:
        m+="5 EMA Strategy me sudhar chahiye"
    return m
try:
    nu=datetime.datetime.utcnow()
    ist=nu+datetime.timedelta(hours=5,minutes=30)
    hr=ist.hour; mi=ist.minute
    st=load()
    SENT=st.get("sent",{})
    msgs=[]
    nm=nifty_trade(st)
    if nm:
        msgs.append(nm)
    for s,d in CO:
        m=human(s,d,st)
        if m:
            msgs.append(m)
    if msgs:
        msg="\n\n".join(msgs)
        print(msg); sd(msg)
    elif hr==15 and mi>=30 and mi<45:
        msg=nifty_daily(st)
        print(msg); sd(msg)
        st["nifty_done"]=[]; save(st)
    elif hr==23 and mi<20:
        msg=daily_report(st)
        print(msg); sd(msg)
        st["done"]=[]; save(st)
    else:
        print("Analysis ho raha hai, Msg nahi bheja")
    save(st)
except Exception as e:
    print("Error:",e)
    try:
        sd("Bot Error: "+str(e))
    except Exception:
        pass
