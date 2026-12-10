import requests, os, datetime
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
TOTAL_FUND = 7000.0
BASE_LEV = 10
COINS = [("BTCUSDT","BTC"),("ETHUSDT","ETH"),("PAXGUSDT","GOLD")]
def send(m):
    try:
        u = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        requests.post(u, data={"chat_id": CHAT_ID, "text": m}, timeout=15)
    except Exception as e:
        print("TG Error:", e)
def gj(p):
    bases = ["https://data-api.binance.vision","https://api.binance.us"]
    h = {"User-Agent":"Mozilla/5.0"}
    for b in bases:
        try:
            r = requests.get(b+p, headers=h, timeout=15)
            d = r.json()
            if isinstance(d, dict) and "code" in d:
                continue
            return d
        except Exception:
            continue
    return None
def ema(cs, n=5):
    o=[]
    e=cs[0]
    k=2/(n+1)
    for c in cs:
        e=c*k+e*(1-k)
        o.append(e)
    return o
def candle(r):
    if len(r) < 5:
        return ("Normal", 0, "Normal")
    o2=float(r[-3][1]); c2=float(r[-3][4])
    o1=float(r[-2][1]); c1=float(r[-2][4])
    h1=float(r[-2][2]); l1=float(r[-2][3])
    o=float(r[-1][1]); c=float(r[-1][4])
    b1=abs(c1-o1)
    u1=h1-max(o1,c1)
    lw1=min(o1,c1)-l1
    t1=h1-l1
    if c2<o2 and c>o and c>(o2+c2)/2:
        return ("MORNING_STAR", 95, "MORNING STAR LONG")
    if c2>o2 and c<o and c<(o2+c2)/2:
        return ("EVENING_STAR", 95, "EVENING STAR SHORT")
    if c2>o2 and c1>o1 and c>o and c1>c2 and c>c1:
        return ("THREE_WHITE", 90, "3 WHITE SOLDIERS LONG")
    if c2<o2 and c1<o1 and c<o and c1<c2 and c<c1:
        return ("THREE_BLACK", 90, "3 BLACK CROWS SHORT")
    if c1>o1 and c2<o2 and c1>o2 and o1<c2:
        return ("BULL_ENG", 90, "BULL ENGULFING LONG")
    if c1<o1 and c2>o2 and c1<o2 and o1>c2:
        return ("BEAR_ENG", 90, "BEAR ENGULFING SHORT")
    if c2<o2 and c1>o1 and o1<c2 and c1>(o2+c2)/2:
        return ("PIERCING", 80, "PIERCING LONG")
    if c2>o2 and c1<o1 and o1>c2 and c1<(o2+c2)/2:
        return ("DARK_CLOUD", 80, "DARK CLOUD SHORT")
    if t1==0:
        return ("Normal", 0, "Normal")
    if lw1>b1*2 and u1<b1*0.5 and c1>o1:
        return ("HAMMER", 80, "HAMMER LONG")
    if u1>b1*2 and lw1<b1*0.5 and c1<o1:
        return ("SHOOTING", 80, "SHOOTING STAR SHORT")
    if b1>t1*0.7 and c1>o1:
        return ("MARU_BULL", 70, "MARUBOZU BULL LONG")
    if b1>t1*0.7 and c1<o1:
        return ("MARU_BEAR", 70, "MARUBOZU BEAR SHORT")
    if b1<t1*0.2:
        return ("DOJI", 20, "DOJI Confusion")
    if c1>o1:
        return ("BULLISH", 50, "Halki Bullish")
    return ("BEARISH", 50, "Halki Bearish")
def news():
    n=datetime.datetime.utcnow()
    ist=n+datetime.timedelta(hours=5, minutes=30)
    h=ist.hour
    if h in [20,21,22,23,0]:
        return ("HIGH", "NEWS: Fed time hai. Entry mat lo.")
    if h in [12,13]:
        return ("MED", "NEWS: UK GDP time hai.")
    return ("NORMAL", "NEWS: Koi badi news nahi.")
def pattern(cs, hs, ls):
    if len(cs) < 30:
        return ("NO", 0, "No Pattern", None)
    c=cs[-30:]; h=hs[-30:]; l=ls[-30:]
    h1=max(h[-30:-15]); h2=max(h[-15:])
    lm=min(l[-25:-10])
    l1=min(l[-30:-15]); l2=min(l[-15:])
    hm=max(h[-25:-10])
    if abs(h1-h2)/h1 < 0.003 and (min(h1,h2)-lm)/min(h1,h2) > 0.01:
        return ("DBL_TOP", 85, "DOUBLE TOP SHORT", "SHORT")
    if abs(l1-l2)/l1 < 0.003 and (hm-max(l1,l2))/max(l1,l2) > 0.01:
        return ("DBL_BOT", 85, "DOUBLE BOTTOM LONG", "LONG")
    lh=max(h[-30:-20]); hh=max(h[-20:-10]); rh=max(h[-10:])
    nk=min([min(l[-30:-20]), min(l[-20:-10]), min(l[-10:])])
    if hh>lh and hh>rh and abs(lh-rh)/hh < 0.01 and (hh-nk)/hh > 0.015:
        return ("HNS", 90, "HEAD SHOULDER SHORT", "SHORT")
    ll=min(l[-30:-20]); hl=min(l[-20:-10]); rl=min(l[-10:])
    nk2=max([max(h[-30:-20]), max(h[-20:-10]), max(h[-10:])])
    if hl<ll and hl<rl and abs(ll-rl)/abs(hl) < 0.01 and (nk2-hl)/abs(hl) > 0.015:
        return ("IHNS", 90, "INV HEAD SHOULDER LONG", "LONG")
    lt=l[-15:]; ht=h[-15:]
    if min(lt[:5]) < min(lt[-5:]) and abs(max(ht)-max(ht[:5]))/max(ht) < 0.003:
        return ("ASC_TRI", 80, "ASC TRIANGLE LONG", "LONG")
    if max(ht[:5]) > max(ht[-5:]) and abs(min(lt)-min(lt[:5]))/min(lt) < 0.003:
        return ("DESC_TRI", 80, "DESC TRIANGLE SHORT", "SHORT")
    if max(ht[:5]) > max(ht[-5:]) and min(lt[:5]) > min(lt[-5:]):
        return ("FALL_WEDGE", 78, "FALLING WEDGE LONG", "LONG")
    if max(ht[:5]) < max(ht[-5:]) and min(lt[:5]) < min(lt[-5:]):
        return ("RISE_WEDGE", 78, "RISING WEDGE SHORT", "SHORT")
    if cs[-25]!=0 and (cs[-15]-cs[-25])/cs[-25] > 0.03:
        return ("BULL_FLAG", 75, "BULL FLAG LONG", "LONG")
    if cs[-25]!=0 and (cs[-15]-cs[-25])/cs[-25] < -0.03:
        return ("BEAR_FLAG", 75, "BEAR FLAG SHORT", "SHORT")
    return ("NO", 0, "No Pattern", None)
def big_tf(sym):
    try:
        out={}
        for tf, k in [("1w","W"),("1d","D"),("4h","4H"),("1h","1H")]:
            r=gj(f"/api/v3/klines?symbol={sym}&interval={tf}&limit=100")
            if not isinstance(r,list) or len(r)<30:
                continue
            cs=[float(x[4]) for x in r]
            hs=[float(x[2]) for x in r]
            ls=[float(x[3]) for x in r]
            p=cs[-1]
            e5=ema(cs,5)[-1]
            e20=ema(cs,20)[-1]
            if p>e5 and e5>e20:
                tr="UPTREND"
            elif p<e5 and e5<e20:
                tr="DOWNTREND"
            else:
                tr="SIDEWAYS"
            sup=max([x for x in ls[-30:] if x<p], default=min(ls[-20:]))
            res=min([x for x in hs[-30:] if x>p], default=max(hs[-20:]))
            pt, ps, ptx, pside = pattern(cs, hs, ls)
            ct, cscore, ctx = candle(r)
            out[k]={"price":p,"trend":tr,"e5":e5,"e20":e20,"sup":sup,"res":res,"pt":pt,"ps":ps,"ptx":ptx,"pside":pside,"ct":ct,"cs":cscore,"ctx":ctx}
        if "1H" not in out:
            return None
        out["price"]=out["1H"]["price"]
        out["sup1h"]=out["1H"]["sup"]
        out["res1h"]=out["1H"]["res"]
        out["t1h"]=out["1H"]["trend"]
        out["t4h"]=out.get("4H",{}).get("trend","SIDEWAYS")
        out["t1d"]=out.get("D",{}).get("trend","SIDEWAYS")
        out["t1w"]=out.get("W",{}).get("trend","SIDEWAYS")
        return out
    except Exception:
        return None
class Trader:
    def __init__(self, total):
        self.total=total; self.bal=total; self.used=0.0
        self.open={}; self.today=[]; self.pnl=0.0
        self.win=0; self.loss=0
    def avail(self):
        return self.total-self.used
    def lev_calc(self, score, strong, ns):
        lev=BASE_LEV; rs=[]
        if score>=90:
            lev=20; rs.append("Strong 10x->20x")
        elif score>=80:
            lev=15; rs.append("Strong 10x->15x")
        elif score>=70:
            lev=12; rs.append("Pattern 10x->12x")
        else:
            rs.append("Normal 10x")
        if strong:
            lev=min(lev+5,25); rs.append("+5x Trend")
        if ns=="HIGH":
            lev=5; rs.append("News me 5x")
        return lev, " | ".join(rs)
    def open_t(self, coin, side, en, sl, tp1, tp2, qty, fu, lev, lr, pa, sr, nw, big, pat):
        if coin in self.open:
            return coin+" trade pehle se khula"
        self.used+=fu
        t={"coin":coin,"side":side,"entry":en,"sl":sl,"tp1":tp1,"tp2":tp2,"qty":qty,"fu":fu,"lev":lev,"lr":lr,"pa":pa,"sr":sr,"nw":nw,"trail":False}
        self.open[coin]=t
        m="TRADE OPEN - "+coin+" "+side+" - "+str(lev)+"x\n"
        m+="Entry "+f"{en:.2f}"+" SL "+f"{sl:.2f}"+" TP1 "+f"{tp1:.2f}"+" TP2 "+f"{tp2:.2f}"+"\n"
        m+="Fund "+f"{fu:.0f}"+" Bacha "+f"{self.avail():.0f}"+" Qty "+f"{qty:.4f}"+"\n"
        m+="Lev Reason: "+lr+"\n"
        m+="Candle: "+pa+"\n"
        m+="Pattern: "+pat+"\n"
        m+="SR "+f"{sr:.2f}"+"\n"+big+"\n"+nw
        return m
    def check_open(self, coin, price):
        if coin not in self.open:
            return None
        t=self.open[coin]; side=t["side"]
        if side=="LONG":
            if price<=t["sl"]:
                pnl=-(self.total*0.01)*(t["lev"]/10)
                r="S/R toot gaya ya News se ulta gaya."
                cm=self.close(t,pnl,"LOSS",r)
                return "FAIL LONG SL HIT "+coin+"\nLoss "+f"{pnl:.0f}"+" Rs\nReason: "+r+"\n"+cm
            if price>=t["tp1"] and not t["trail"]:
                t["sl"]=t["entry"]; t["trail"]=True
                pp=(self.total*0.01)*(t["lev"]/10)
                return "TP1 HIT "+coin+" LONG SL Trail\nProfit +"+f"{pp:.0f}"+" Rs\nSL Entry pe gaya. Risk Free."
            if price>=t["tp2"]:
                pnl=(self.total*0.01)*2*(t["lev"]/10)
                cm=self.close(t,pnl,"WIN","TP2 hit")
                return "WIN LONG TP2 "+coin+"\nProfit +"+f"{pnl:.0f}"+" Rs\n"+cm
        else:
            if price>=t["sl"]:
                pnl=-(self.total*0.01)*(t["lev"]/10)
                r="S/R toot gaya ya News se ulta gaya."
                cm=self.close(t,pnl,"LOSS",r)
                return "FAIL SHORT SL HIT "+coin+"\nLoss "+f"{pnl:.0f}"+" Rs\nReason: "+r+"\n"+cm
            if price<=t["tp1"] and not t["trail"]:
                t["sl"]=t["entry"]; t["trail"]=True
                pp=(self.total*0.01)*(t["lev"]/10)
                return "TP1 HIT "+coin+" SHORT SL Trail\nProfit +"+f"{pp:.0f}"+" Rs\nSL Entry pe gaya. Risk Free."
            if price<=t["tp2"]:
                pnl=(self.total*0.01)*2*(t["lev"]/10)
                cm=self.close(t,pnl,"WIN","TP2 hit")
                return "WIN SHORT TP2 "+coin+"\nProfit +"+f"{pnl:.0f}"+" Rs\n"+cm
        return None
    def close(self, t, pnl, res, reason):
        self.used-=t["fu"]; self.bal+=pnl; self.pnl+=pnl
        if res=="WIN":
            self.win+=1
        else:
            self.loss+=1
        self.today.append({"coin":t["coin"],"side":t["side"],"pnl":pnl,"res":res,"reason":reason,"lev":t["lev"]})
        del self.open[t["coin"]]
        return "Bal "+f"{self.bal:.0f}"+" Aaj P&L "+f"{self.pnl:+.0f}"+" Win "+str(self.win)+" Loss "+str(self.loss)
    def daily(self):
        if not self.today:
            return "DAILY REPORT - Aaj koi trade band nahi hua."
        tot=len(self.today)
        wins=[x for x in self.today if x["res"]=="WIN"]
        losses=[x for x in self.today if x["res"]=="LOSS"]
        m="DAILY REPORT\n"
        m+="Total "+str(tot)+" Win "+str(len(wins))+" Loss "+str(len(losses))+"\n"
        m+="Profit +"+f"{sum([x['pnl'] for x in wins]):.0f}"+" Loss "+f"{sum([x['pnl'] for x in losses]):.0f}"+"\n"
        m+="Net "+f"{self.pnl:+.0f}"+" Bal "+f"{self.bal:.0f}"+"\n"
        for x in wins:
            m+="WIN "+x["coin"]+" "+x["side"]+" +"+f"{x['pnl']:.0f}"+"\n"
        for x in losses:
            m+="LOSS "+x["coin"]+" "+x["side"]+" "+f"{x['pnl']:.0f}"+" Reason: "+x["reason"]+"\n"
        return m
def pat_alert(sym, disp):
    try:
        big=big_tf(sym)
        if not big:
            return None
        ms=[]
        for k, lab in [("W","WEEKLY"),("D","DAILY"),("4H","4H"),("1H","1H")]:
            if k not in big:
                continue
            inf=big[k]
            if inf["ps"]>=75:
                ms.append("PATTERN ALERT "+disp+" "+lab+"\nPattern: "+inf["ptx"]+"\nTrend: "+inf["trend"]+" Price "+f"{inf['price']:.2f}"+"\nCandle: "+inf["ctx"])
        if ms:
            return "\n\n".join(ms)
        return None
    except Exception:
        return None
def check_5m(sym, disp, tr):
    try:
        big=big_tf(sym)
        if not big:
            return None
        r5=gj(f"/api/v3/klines?symbol={sym}&interval=5m&limit=100")
        if not isinstance(r5,list) or len(r5)<20:
            return None
        cs=[float(x[4]) for x in r5]
        hs=[float(x[2]) for x in r5]
        ls=[float(x[3]) for x in r5]
        p5=cs[-1]
        e5list=ema(cs,5)
        lo=float(r5[-2][1]); lc=float(r5[-2][4])
        lh=float(r5[-2][2]); ll=float(r5[-2][3])
        e_at=e5list[-2]
        ct, cscore, ctx = candle(r5)
        pt, pscore, ptx, pside = pattern(cs, hs, ls)
        best_pat=""; best_ps=0; best_side=None
        for k in ["W","D","4H","1H"]:
            if k in big and big[k]["ps"]>best_ps:
                best_ps=big[k]["ps"]; best_pat=k+" "+big[k]["ptx"]; best_side=big[k]["pside"]
        fin_pat=ptx; fin_ps=pscore; fin_side=pside
        if best_ps>pscore:
            fin_pat="BIG PATTERN "+best_pat; fin_ps=best_ps; fin_side=best_side
        ns, ntxt = news()
        cm=tr.check_open(disp, p5)
        if cm:
            return cm
        big_txt="BIG TF: W "+big["t1w"]+" D "+big["t1d"]+" 4H "+big["t4h"]+" 1H "+big["t1h"]
        score=0; rs=[]
        is_long=False; is_short=False; r5ema=""
        if lh < e_at and lc > lo:
            is_long=True; score+=40; r5ema="5m 5EMA LONG"; rs.append("5EMA +40")
        elif ll > e_at and lc < lo:
            is_short=True; score+=40; r5ema="5m 5EMA SHORT"; rs.append("5EMA +40")
        else:
            if abs(p5-e_at)/p5 < 0.002:
                score+=15; rs.append("Price 5EMA paas +15")
        ds=abs(p5-big["sup1h"])/p5; dr=abs(p5-big["res1h"])/p5
        at_sr=None; sr=None
        if ds<0.005:
            at_sr="SUPPORT"; sr=big["sup1h"]; score+=30; rs.append("Support paas +30")
        elif dr<0.005:
            at_sr="RESISTANCE"; sr=big["res1h"]; score+=30; rs.append("Resistance paas +30")
        elif ds<0.01 or dr<0.01:
            score+=10; rs.append("SR paas +10")
        if cscore>=90:
            score+=20; rs.append("Candle Strong +20")
        elif cscore>=80:
            score+=20; rs.append("Candle Strong +20")
        elif cscore>=70:
            score+=15; rs.append("Candle +15")
        elif cscore>=50:
            score+=5; rs.append("Halki Candle +5")
        if fin_ps>=85:
            score+=35; rs.append("Pattern bada +35")
        elif fin_ps>=75:
            score+=25; rs.append("Pattern +25")
        side="LONG" if is_long else "SHORT" if is_short else None
        if not side:
            if ct in ["HAMMER","BULL_ENG","MORNING_STAR","PIERCING"] or fin_side=="LONG":
                side="LONG"
            elif ct in ["SHOOTING","BEAR_ENG","EVENING_STAR","DARK_CLOUD"] or fin_side=="SHORT":
                side="SHORT"
            elif at_sr=="SUPPORT" and lc>lo:
                side="LONG"
            elif at_sr=="RESISTANCE" and lc<lo:
                side="SHORT"
        if side=="LONG" and big["t1d"]=="UPTREND" and big["t4h"]=="UPTREND":
            score+=10; rs.append("Trend LONG +10")
        elif side=="SHORT" and big["t1d"]=="DOWNTREND" and big["t4h"]=="DOWNTREND":
            score+=10; rs.append("Trend SHORT +10")
        if ns=="HIGH":
            score-=30; rs.append("News -30")
        if score < 50:
            return None
        if not side:
            return None
        if score>=50 and score<70:
            return "IMPORTANT ALERT "+disp+" Move aa sakta hai\nPrice "+f"{p5:.2f}"+" Side "+side+" Score "+str(score)+"\n"+r5ema+"\nPattern: "+fin_pat+"\nCandle: "+ctx+"\n"+big_txt+"\nScore: "+", ".join(rs)+"\n"+ntxt
        en=lh if side=="LONG" else ll
        sl=ll if side=="LONG" else lh
        if not is_long and not is_short:
            en=p5; sl=ll if side=="LONG" else lh
        risk=abs(en-sl) if en!=sl else p5*0.005
        tp1=en+risk if side=="LONG" else en-risk
        tp2=en+risk*2 if side=="LONG" else en-risk*2
        strong=(big["t1h"]==big["t4h"])
        lev, lr = tr.lev_calc(cscore, strong, ns)
        av=tr.avail()
        if av<=0:
            return "Fund khatam "+f"{av:.0f}"
        risk_amt=TOTAL_FUND*0.01*(lev/10)
        qty=risk_amt/risk if risk else 0
        fu=(qty*en)/lev
        if fu>av*0.4 and len(tr.open)>0:
            fu=av*0.4; qty=fu*lev/en if en else 0
        if ns=="HIGH" and cscore<90:
            return "Setup mila par News se Entry roki "+disp+" "+side+" Score "+str(score)+"\n"+ntxt
        al="ENTRY CONFIRM Score "+str(score)+" "+disp+" "+side+"\n"+r5ema+"\nPattern: "+fin_pat+"\nCandle: "+ctx+"\nScore: "+", ".join(rs)+"\n"+big_txt+"\n"
        tm=tr.open_t(disp, side, en, sl, tp1, tp2, qty, fu, lev, lr, ctx, sr if sr else p5, ntxt, big_txt, fin_pat)
        return al+"\n"+tm
    except Exception as e:
        return None
def full_an
