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
        print("NIFTY Premium Error:",e)
        return None, 0, 0
def get_btc_option_premium(spot, side):
    # side = CALL ya PUT, Deribit se LIVE Premium
    try:
        # Sabse nazdeek wali Expiry nikalenge - Deribit se
        r=requests.get("https://www.deribit.com/api/v2/public/get_instruments?currency=BTC&kind=option&expired=false",timeout=15)
        d=r.json()
        insts=d.get("result",[])
        if not insts:
            return None, 0, "", 0
        # Spot ke sabse nazdeek Strike
        target_strike=int(round(spot/100)*100)
        # Expiry - Aaj se 7 din ke andar wali sabse nazdeek expiry
        now_ms=datetime.datetime.utcnow().timestamp()*1000
        best=None
        best_diff=999999999
        for ins in insts:
            if ins.get("strike")!=target_strike:
                continue
            if ins.get("option_type")!=("call" if side=="CALL" else "put"):
                continue
            exp=ins.get("expiration_timestamp",0)
            if exp<=now_ms:
                continue
            diff=abs(exp-now_ms)
            if diff<best_diff:
                best_diff=diff
                best=ins
        if best is None:
            # Agar exact strike nahi mila to nazdeek wala strike le lo
            for ins in insts:
                if ins.get("option_type")!=("call" if side=="CALL" else "put"):
                    continue
                exp=ins.get("expiration_timestamp",0)
                if exp<=now_ms:
                    continue
                if abs(ins.get("strike",0)-target_strike)<500:
                    best=ins
                    break
        if best is None:
            return None, 0, "", 0
        name=best["instrument_name"]
        r2=requests.get("https://www.deribit.com/api/v2/public/ticker?instrument_name="+name,timeout=15)
        d2=r2.json()
        res=d2.get("result",{})
        prem=float(res.get("last_price",0))
        iv=float(res.get("implied_volatility",0))
        oi=int(res.get("open_interest",0))
        return prem, iv, name, oi
    except Exception as e:
        print("BTC Premium Error:",e)
        return None, 0, "", 0
def em(cs,n=5):
    o=[]
    e=cs[0]
    k=2/(n+1)
    for c in cs:
        e=c*k+e*(1-k)
        o.append(e)
    return o
def rsi_calc(cs):
    try:
        gains=0; losses=0
        for i in range(1,15):
            ch=cs[-i]-cs[-i-1]
            if ch>0:
                gains+=ch
            else:
                losses+=abs(ch)
        if losses==0:
            return 70
        rs=gains/14/(losses/14+0.0001)
        return 100-(100/(1+rs))
    except Exception:
        return 50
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
        return "HAMMER",40,"LONG"
    if up>body*2 and c<o:
        return "SHOOTING",40,"SHORT"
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
        is_open_trade=bool(st.get("nifty_open"))
        if not is_open_trade:
            if hr<9 or (hr==9 and mi<15) or hr>15 or (hr==15 and mi>=30):
                return None
        rD=gj_yahoo("^NSEI","1d","100d")
        r4=gj_yahoo("^NSEI","60m","30d")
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
        t4,p4,cs4=trend(r4)
        t1,p1,cs1=trend(r1)
        s1,r1v=sr_calc(r1,p1)
        if is_open_trade:
            t=st["nifty_open"]
            side=t.get("side","LONG"); en=t.get("en",p5); sl=t.get("sl",p5); prem=t.get("prem",100)
            strike=t.get("strike",int(round(en/50)*50))
            cur_prem_live, _, _ = get_live_premium(strike, "CE" if side=="LONG" else "PE")
            if cur_prem_live is not None and cur_prem_live>0:
                cur_prem=cur_prem_live
            else:
                cur_prem=prem + (p5-en)*0.5 if side=="LONG" else prem + (en-p5)*0.5
            if cur_prem<=t.get("sl_prem",prem-25):
                pnl=(cur_prem-prem)*75
                reason="Premium SL kata - Strategy SL hit"
                st["nifty_done"].append({"c":"NIFTY","s":side,"p":pnl,"r":reason,"en":en,"ex":p5,"opt":t.get("opt","")})
                st["nifty_open"]={}; save(st)
                return "TRADE CLOSE NIFTY "+t.get("opt","")+"\nEntry Premium LIVE "+N(prem)+" Exit Premium LIVE "+N(cur_prem)+"\nNifty Exit "+N(p5)+"\nP&L "+N(pnl)+"\nReason: "+reason
            if t.get("trail",0)==0 and cur_prem>=t.get("tp1_prem",prem+30):
                t["sl"]=en; t["trail"]=1; t["sl_prem"]=prem; st["nifty_open"]=t; save(st)
                return "TP1 HIT NIFTY "+t.get("opt","")+"\nPremium LIVE "+N(cur_prem)+"\nSL ab Entry Premium "+N(prem)+" pe. Ab Risk Free"
            if hr==15 and mi>=30:
                pnl=(cur_prem-prem)*75
                st["nifty_done"].append({"c":"NIFTY","s":side,"p":pnl,"r":"Market band - 3:30 Square Off","en":en,"ex":p5,"opt":t.get("opt","")})
                st["nifty_open"]={}; save(st)
                return "TRADE CLOSE NIFTY "+t.get("opt","")+" - MARKET BAND\nExit Premium LIVE "+N(cur_prem)+"\nP&L "+N(pnl)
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
        if side=="LONG" and t1!="UP":
            return None
        if side=="SHORT" and t1!="DOWN":
            return None
        rsi=rsi_calc(cs5)
        if side=="LONG" and (rsi<40 or rsi>70):
            return None
        if side=="SHORT" and (rsi<30 or rsi>60):
            return None
        vols=[float(x[5]) for x in r5]
        avg_vol=sum(vols[-20:-1])/19 if len(vols)>20 else vols[-1]
        if vols[-2] < avg_vol*1.2:
            return None
        sc=0; rs=[]
        if tD=="UP" and side=="LONG":
            sc+=15; rs.append("1D UP +15 - Analysis")
        if tD=="DOWN" and side=="SHORT":
            sc+=15; rs.append("1D DOWN +15 - Analysis")
        if t4=="UP" and side=="LONG":
            sc+=15; rs.append("4H UP +15 - Analysis")
        if t4=="DOWN" and side=="SHORT":
            sc+=15; rs.append("4H DOWN +15 - Analysis")
        if t1=="UP" and side=="LONG":
            sc+=10; rs.append("1H UP +10 - Entry Boss")
        if t1=="DOWN" and side=="SHORT":
            sc+=10; rs.append("1H DOWN +10 - Entry Boss")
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
        if sc<80:
            return None
        free=free_nifty(st)
        if free<500:
            return None
        en=p5; sl=l5 if side=="LONG" else h5; risk=abs(en-sl)
        if risk<p5*0.002:
            risk=p5*0.002
            sl=en-risk if side=="LONG" else en+risk
        is_counter=False
        if side=="LONG" and tD=="DOWN" and t4=="DOWN":
            is_counter=True
        if side=="SHORT" and tD=="UP" and t4=="UP":
            is_counter=True
        strike=int(round(en/50)*50)
        opt=str(strike)+" CE" if side=="LONG" else str(strike)+" PE"
        prem_live, iv_live, oi_live = get_live_premium(strike, "CE" if side=="LONG" else "PE")
        if prem_live is None or prem_live<=0:
            print("NIFTY Live Premium nahi mila, Entry nahi li")
            return None
        prem=prem_live
        sl_prem=prem - risk*0.5
        if sl_prem<5:
            sl_prem=5
        tp1_prem=prem + risk*0.5
        qty=1
        fu=prem*75
        if is_counter:
            fu=fu/2
        st["nifty_open"]={"side":side,"en":en,"sl":sl,"tp1":en+risk if side=="LONG" else en-risk,"trail":0,"best":en,"qty":qty,"fund":fu,"opt":opt,"prem":prem,"tp1_prem":tp1_prem,"strike":strike,"sl_prem":sl_prem,"iv":iv_live,"oi":oi_live,"counter":is_counter}
        save(st)
        m="ENTRY NIFTY OPTION "+side+" Score "+N(sc)+"\n\n"
        if is_counter:
            m+="⚠️ COUNTER-TREND Trade hai - Bada Trend ulta hai, isliye Fund aadha\n"
        else:
            m+="✅ TREND KE SAATH Trade hai - Bada + Chhota dono ek taraf\n"
        m+="OPTION: "+opt+" BUY - Spot Analysis pe Option Trade\nNifty Spot "+N(en)+" Strike "+N(strike)+"\n"
        m+="Premium LIVE "+N(prem)+" Lot 1 (75 qty) IV "+N(iv_live)+"% OI "+N(oi_live)+"\n"
        m+="SL Premium "+N(sl_prem)+" TP1 Premium "+N(tp1_prem)+"\n"
        m+="SL Nifty "+N(sl)+" TP1 Nifty "+N(en+risk if side=="LONG" else en-risk)+"\n"
        m+="BADA TF ANALYSIS: 1D "+tD+" 4H "+t4+"\nCHHOTA TF ENTRY: 1H "+t1+" 5m Pullback\n"
        m+="Score: "+", ".join(rs)+"\nSupport/Resistance: "+sr_txt+" Candle: "+cname+" Pattern: "+pname+" RSI: "+N(rsi)+"\n"
        m+="Fund NIFTY Alag 7000, Bacha "+N(free-fu)+" / 7000\n"
        return m
    except Exception as e:
        print("Nifty Error:",e)
        return None
def nifty_daily(st):
    if not st.get("nifty_done"):
        return "NIFTY DAILY REPORT - 3:30 PM\nAaj NIFTY me koi Option Trade Close nahi hua\nSetup hi nahi bana - Score 80 nahi aaya"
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
            is_opt=t.get("is_option",False)
            prem=t.get("prem",0)
            # OPTION TRADE HAI TO PREMIUM PE TRAIL / SL
            if is_opt and disp=="BTC":
                strike=t.get("strike",int(round(en/100)*100))
                cur_prem_live, _, btc_name, _ = get_btc_option_premium(p5, "CALL" if side=="LONG" else "PUT")
                if cur_prem_live is not None and cur_prem_live>0:
                    cur_prem=cur_prem_live
                else:
                    cur_prem=prem + (p5-en)*0.05 if side=="LONG" else prem + (en-p5)*0.05
                if cur_prem<=t.get("sl_prem",prem-50):
                    pnl=(cur_prem-prem)*1
                    reason="BTC Option Premium SL kata"
                    del st["open"][disp]; st["cool"][disp]=datetime.datetime.utcnow().timestamp()
                    st["done"].append({"c":"BTC-OPT","s":side,"p":pnl,"r":reason,"en":en,"ex":p5}); save(st)
                    return "TRADE CLOSE BTC OPTION "+t.get("opt","")+"\nEntry Premium LIVE "+N(prem)+" Exit Premium LIVE "+N(cur_prem)+"\nBTC Exit "+N(p5)+"\nP&L "+N(pnl)+"\nReason: "+reason
                if t.get("trail",0)==0 and cur_prem>=t.get("tp1_prem",prem+50):
                    t["trail"]=1; t["sl_prem"]=prem; st["open"][disp]=t; save(st)
                    return "TP1 HIT BTC OPTION "+t.get("opt","")+"\nPremium LIVE "+N(cur_prem)+"\nSL ab Entry Premium "+N(prem)+" pe. Ab Risk Free"
                return None
            # NORMAL TRADE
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
        if side=="LONG" and t1!="UP":
            return None
        if side=="SHORT" and t1!="DOWN":
            return None
        rsi=rsi_calc(cs5)
        if side=="LONG" and (rsi<40 or rsi>70):
            return None
        if side=="SHORT" and (rsi<30 or rsi>60):
            return None
        vols=[float(x[5]) for x in r5]
        avg_vol=sum(vols[-20:-1])/19 if len(vols)>20 else vols[-1]
        if vols[-2] < avg_vol*1.2:
            return None
        sc=0; rs=[]
        if tW=="UP" and side=="LONG":
            sc+=10; rs.append("Weekly UP +10 - Analysis")
        if tW=="DOWN" and side=="SHORT":
            sc+=10; rs.append("Weekly DOWN +10 - Analysis")
        if tD=="UP" and side=="LONG":
            sc+=15; rs.append("1D UP +15 - Analysis")
        if tD=="DOWN" and side=="SHORT":
            sc+=15; rs.append("1D DOWN +15 - Analysis")
        if t4=="UP" and side=="LONG":
            sc+=15; rs.append("4H UP +15 - Analysis")
        if t4=="DOWN" and side=="SHORT":
            sc+=15; rs.append("4H DOWN +15 - Analysis")
        if t1=="UP" and side=="LONG":
            sc+=10; rs.append("1H UP +10 - Entry Boss")
        if t1=="DOWN" and side=="SHORT":
            sc+=10; rs.append("1H DOWN +10 - Entry Boss")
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
        if sc<80:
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
        is_counter=False
        if side=="LONG" and tW=="DOWN" and tD=="DOWN":
            is_counter=True
        if side=="SHORT" and tW=="UP" and tD=="UP":
            is_counter=True
        if side=="LONG" and tD=="DOWN" and t4=="DOWN":
            is_counter=True
        if side=="SHORT" and tD=="UP" and t4=="UP":
            is_counter=True
        if is_counter:
            fu=fu/2; qty=qty/2
        if fu>2000:
            fu=2000; qty=fu*lv/en
            if is_counter:
                fu=1000; qty=fu*lv/en
        if fu>free:
            fu=free; qty=fu*lv/en
        # BTC 100% SURE = OPTION TRADE
        is_btc_option=False
        btc_opt=""; btc_strike=0; btc_prem=0; btc_sl_prem=0; btc_tp1_prem=0; btc_iv=0; btc_name=""
        if disp=="BTC" and sc>=95:
            is_btc_option=True
            btc_strike=int(round(en/100)*100)
            btc_opt=str(btc_strike)+" CALL" if side=="LONG" else str(btc_strike)+" PUT"
            prem_live_btc, iv_btc, name_btc, oi_btc = get_btc_option_premium(en, "CALL" if side=="LONG" else "PUT")
            if prem_live_btc is None or prem_live_btc<=0:
                print("BTC Live Premium nahi mila, Normal Trade lega")
                is_btc_option=False
            else:
                btc_prem=prem_live_btc; btc_iv=iv_btc; btc_name=name_btc
                btc_sl_prem=btc_prem - risk*0.05
                if btc_sl_prem<5:
                    btc_sl_prem=5
                btc_tp1_prem=btc_prem + risk*0.05
                fu=btc_prem*1
                if is_counter:
                    fu=fu/2
        st["open"][disp]={"side":side,"en":en,"sl":sl,"tp1":tp1,"trail":0,"best":en,"qty":qty,"fund":fu,"counter":is_counter,"is_option":is_btc_option}
        if is_btc_option:
            st["open"][disp]["opt"]=btc_opt
            st["open"][disp]["strike"]=btc_strike
            st["open"][disp]["prem"]=btc_prem
            st["open"][disp]["sl_prem"]=btc_sl_prem
            st["open"][disp]["tp1_prem"]=btc_tp1_prem
            st["open"][disp]["iv"]=btc_iv
            st["open"][disp]["btc_name"]=btc_name
        save(st)
        if is_btc_option:
            m="ENTRY BTC OPTION "+side+" Score "+N(sc)+" - 100% SURE TRADE\n\n"
            m+="OPTION: "+btc_opt+" BUY - Spot Analysis pe Option Trade\n"
            m+="BTC Spot "+N(en)+" Strike "+N(btc_strike)+" Instrument "+btc_name+"\n"
            m+="Premium LIVE "+N(btc_prem)+" IV "+N(btc_iv)+"%\n"
            m+="SL Premium "+N(btc_sl_prem)+" TP1 Premium "+N(btc_tp1_prem)+"\n"
            m+="SL BTC "+N(sl)+" TP1 BTC "+N(tp1)+"\n"
            m+="BADA TF ANALYSIS: Weekly "+tW+" 1D "+tD+" 4H "+t4+"\nCHHOTA TF ENTRY: 1H "+t1+" 5m Pullback\n"
            m+="Score: "+", ".join(rs)+"\nCandle: "+cname+" Pattern: "+pname+" RSI: "+N(rsi)+"\n"
            m+="Fund "+N(fu)+" / 7000 - Option me Risk kam\n"
            msgs.append(m)
            return "\n\n".join(msgs)
        m="ENTRY "+disp+" "+side+" Score "+N(sc)+"\n\n"
        if is_counter:
            m+="⚠️ COUNTER-TREND Trade hai - Bada Trend ulta hai, isliye Fund aadha\n"
        else:
            m+="✅ TREND KE SAATH Trade hai - Bada + Chhota dono ek taraf\n"
        m+="TRADE KA LOGIC - HUMAN ANALYSIS:\n"
        m+="1. NEWS: "+news_txt+"\n"
        m+="2. BADA TF ANALYSIS: Weekly "+tW+" 1D "+tD+" 4H "+t4+" - Sirf Analysis, Entry nahi rokega\n"
        m+="3. CHHOTA TF ENTRY: 1H "+t1+" 5m Pullback - Entry ka Boss\n"
        m+="4. PRICE ACTION: 5 EMA Pullback\n"
        m+="5. SUPPORT RESISTANCE: "+sr_txt+"\n"
        m+="6. PATTERN: "+pname+"\n"
        m+="7. CANDLE: "+cname+" RSI: "+N(rsi)+"\n\n"
        m+="Score: "+", ".join(rs)+"\n\n"
        m+="En "+N(en)+" SL "+N(sl)+"\nTP1 "+N(tp1)+" Trail ON\n"
        m+="Lev "+str(lv)+"x Fund "+N(fu)+"\n"
        m+="Bacha Fund "+N(free-fu)+" / 7000\n"
        m+="Ab Trail hoga jab tak Reversal na aaye"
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
