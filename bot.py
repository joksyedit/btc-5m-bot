import requests, os, datetime
TOKEN=os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT=os.environ.get("TELEGRAM_CHAT_ID")
FUND=7000.0
LEV0=10
CO=[("BTCUSDT","BTC"),("ETHUSDT","ETH"),("PAXGUSDT","GOLD")]
def N(x):
    return str(int(x))
def sd(m):
    try:
        u="https://api.telegram.org/bot"+TOKEN+"/sendMessage"
        requests.post(u,data={"chat_id":CHAT,"text":m},timeout=15)
    except Exception as e:
        print("TG Err:",e)
def gj(p):
    bs=["https://data-api.binance.vision","https://api.binance.us"]
    h={"User-Agent":"Mozilla/5.0"}
    for b in bs:
        try:
            r=requests.get(b+p,headers=h,timeout=15)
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
def cd(r):
    if len(r)<5:
        return ("N",0,"Normal")
    o2=float(r[-3][1])
    c2=float(r[-3][4])
    o1=float(r[-2][1])
    c1=float(r[-2][4])
    h1=float(r[-2][2])
    l1=float(r[-2][3])
    o=float(r[-1][1])
    c=float(r[-1][4])
    b1=abs(c1-o1)
    u1=h1-max(o1,c1)
    w1=min(o1,c1)-l1
    t1=h1-l1
    if c2<o2 and c>o and c>(o2+c2)/2:
        return ("MS",95,"MORNING STAR LONG")
    if c2>o2 and c<o and c<(o2+c2)/2:
        return ("ES",95,"EVENING STAR SHORT")
    if c2>o2 and c1>o1 and c>o and c1>c2 and c>c1:
        return ("TW",90,"3 WHITE LONG")
    if c2<o2 and c1<o1 and c<o and c1<c2 and c<c1:
        return ("TB",90,"3 BLACK SHORT")
    if c1>o1 and c2<o2 and c1>o2 and o1<c2:
        return ("BE",90,"BULL ENG LONG")
    if c1<o1 and c2>o2 and c1<o2 and o1>c2:
        return ("BE2",90,"BEAR ENG SHORT")
    if c2<o2 and c1>o1 and o1<c2 and c1>(o2+c2)/2:
        return ("PI",80,"PIERCING LONG")
    if c2>o2 and c1<o1 and o1>c2 and c1<(o2+c2)/2:
        return ("DC",80,"DARK CLOUD SHORT")
    if t1==0:
        return ("N",0,"Normal")
    if w1>b1*2 and u1<b1*0.5 and c1>o1:
        return ("HM",80,"HAMMER LONG")
    if u1>b1*2 and w1<b1*0.5 and c1<o1:
        return ("SS",80,"SHOOTING SHORT")
    if b1>t1*0.7 and c1>o1:
        return ("MB",70,"MARUBOZU BULL")
    if b1>t1*0.7 and c1<o1:
        return ("MB2",70,"MARUBOZU BEAR")
    if b1<t1*0.2:
        return ("DJ",20,"DOJI")
    if c1>o1:
        return ("BL",50,"Halki Bullish")
    return ("BR",50,"Halki Bearish")
def nw():
    n=datetime.datetime.utcnow()
    ist=n+datetime.timedelta(hours=5,minutes=30)
    h=ist.hour
    if h in [20,21,22,23,0]:
        return ("HIGH","NEWS Fed time. Entry mat lo.")
    if h in [12,13]:
        return ("MED","NEWS UK GDP time.")
    return ("NORMAL","NEWS Koi badi news nahi.")
def pt(cs,hs,ls):
    if len(cs)<30:
        return ("NO",0,"No Pattern",None)
    c=cs[-30:]
    h=hs[-30:]
    l=ls[-30:]
    h1=max(h[-30:-15])
    h2=max(h[-15:])
    lm=min(l[-25:-10])
    l1=min(l[-30:-15])
    l2=min(l[-15:])
    hm=max(h[-25:-10])
    if abs(h1-h2)/h1<0.003 and (min(h1,h2)-lm)/min(h1,h2)>0.01:
        return ("DT",85,"DOUBLE TOP SHORT","SHORT")
    if abs(l1-l2)/l1<0.003 and (hm-max(l1,l2))/max(l1,l2)>0.01:
        return ("DB",85,"DOUBLE BOTTOM LONG","LONG")
    lh=max(h[-30:-20])
    hh=max(h[-20:-10])
    rh=max(h[-10:])
    nk=min([min(l[-30:-20]),min(l[-20:-10]),min(l[-10:])])
    if hh>lh and hh>rh and abs(lh-rh)/hh<0.01 and (hh-nk)/hh>0.015:
        return ("HS",90,"HEAD SHOULDER SHORT","SHORT")
    ll=min(l[-30:-20])
    hl=min(l[-20:-10])
    rl=min(l[-10:])
    nk2=max([max(h[-30:-20]),max(h[-20:-10]),max(h[-10:])])
    if hl<ll and hl<rl and abs(ll-rl)/abs(hl)<0.01 and (nk2-hl)/abs(hl)>0.015:
        return ("IHS",90,"INV HEAD LONG","LONG")
    lt=l[-15:]
    ht=h[-15:]
    if min(lt[:5])<min(lt[-5:]) and abs(max(ht)-max(ht[:5]))/max(ht)<0.003:
        return ("AT",80,"ASC TRI LONG","LONG")
    if max(ht[:5])>max(ht[-5:]) and abs(min(lt)-min(lt[:5]))/min(lt)<0.003:
        return ("DT2",80,"DESC TRI SHORT","SHORT")
    if max(ht[:5])>max(ht[-5:]) and min(lt[:5])>min(lt[-5:]):
        return ("FW",78,"FALL WEDGE LONG","LONG")
    if max(ht[:5])<max(ht[-5:]) and min(lt[:5])<min(lt[-5:]):
        return ("RW",78,"RISE WEDGE SHORT","SHORT")
    if cs[-25]!=0 and (cs[-15]-cs[-25])/cs[-25]>0.03:
        return ("BF",75,"BULL FLAG LONG","LONG")
    if cs[-25]!=0 and (cs[-15]-cs[-25])/cs[-25]<-0.03:
        return ("BF2",75,"BEAR FLAG SHORT","SHORT")
    return ("NO",0,"No Pattern",None)
def bg(sym):
    try:
        out={}
        for tf,k in [("1w","W"),("1d","D"),("4h","4H"),("1h","1H")]:
            r=gj("/api/v3/klines?symbol="+sym+"&interval="+tf+"&limit=100")
            if not isinstance(r,list) or len(r)<30:
                continue
            cs=[float(x[4]) for x in r]
            hs=[float(x[2]) for x in r]
            ls=[float(x[3]) for x in r]
            p=cs[-1]
            e5=em(cs,5)[-1]
            e20=em(cs,20)[-1]
            if p>e5 and e5>e20:
                tr="UP"
            elif p<e5 and e5<e20:
                tr="DOWN"
            else:
                tr="SIDE"
            sup=max([x for x in ls[-30:] if x<p],default=min(ls[-20:]))
            res=min([x for x in hs[-30:] if x>p],default=max(hs[-20:]))
            a,b,ctxt,dside=pt(cs,hs,ls)
            e,f,gtxt=cd(r)
            out[k]={"p":p,"tr":tr,"e5":e5,"e20":e20,"sup":sup,"res":res,"ps":b,"ptx":ctxt,"pside":dside,"cs":f,"ctx":gtxt}
        if "1H" not in out:
            return None
        out["p"]=out["1H"]["p"]
        out["s1"]=out["1H"]["sup"]
        out["r1"]=out["1H"]["res"]
        out["t1"]=out["1H"]["tr"]
        out["t4"]=out.get("4H",{}).get("tr","SIDE")
        out["td"]=out.get("D",{}).get("tr","SIDE")
        out["tw"]=out.get("W",{}).get("tr","SIDE")
        return out
    except Exception:
        return None
class TR:
    def __init__(self,tot):
        self.tot=tot
        self.bal=tot
        self.used=0.0
        self.op={}
        self.td=[]
        self.pnl=0.0
        self.w=0
        self.l=0
    def av(self):
        return self.tot-self.used
    def lv(self,sc,st,ns):
        lv=LEV0
        rs=[]
        if sc>=90:
            lv=20
            rs.append("Strong 20x")
        elif sc>=80:
            lv=15
            rs.append("Strong 15x")
        elif sc>=70:
            lv=12
            rs.append("Pattern 12x")
        else:
            rs.append("Normal 10x")
        if st:
            lv=min(lv+5,25)
            rs.append("+5x Trend")
        if ns=="HIGH":
            lv=5
            rs.append("News 5x")
        return lv," | ".join(rs)
    def ot(self,coin,side,en,sl,tp1,tp2,qty,fu,lv,lr,pa,sr,nw2,big,pat):
        if coin in self.op:
            return coin+" trade khula hai"
        self.used+=fu
        t={"coin":coin,"side":side,"en":en,"sl":sl,"tp1":tp1,"tp2":tp2,"qty":qty,"fu":fu,"lv":lv,"pa":pa,"sr":sr,"nw":nw2,"tr":False}
        self.op[coin]=t
        m="TRADE OPEN "+coin+" "+side+" "+str(lv)+"x\n"
        m+="En "+N(en)+" SL "+N(sl)+" TP1 "+N(tp1)+" TP2 "+N(tp2)+"\n"
        m+="Fund "+N(fu)+" Bacha "+N(self.av())+" Qty "+N(qty)+"\n"
        m+="Lev: "+lr+"\n"
        m+="Candle: "+pa+"\n"
        m+="Pattern: "+pat+"\n"
        m+="SR "+N(sr)+"\n"+big+"\n"+nw2
        return m
    def ck(self,coin,price):
        if coin not in self.op:
            return None
        t=self.op[coin]
        side=t["side"]
        if side=="LONG":
            if price<=t["sl"]:
                pnl=-(self.tot*0.01)*(t["lv"]/10)
                r="SR toot gaya ya News ulta."
                cm=self.cl(t,pnl,"LOSS",r)
                return "FAIL LONG "+coin+"\nLoss "+N(pnl)+"\n"+r+"\n"+cm
            if price>=t["tp1"] and not t["tr"]:
                t["sl"]=t["en"]
                t["tr"]=True
                pp=(self.tot*0.01)*(t["lv"]/10)
                return "TP1 HIT "+coin+" LONG SL Trail\nProfit +"+N(pp)+"\nSL Entry pe. Risk Free."
            if price>=t["tp2"]:
                pnl=(self.tot*0.01)*2*(t["lv"]/10)
                cm=self.cl(t,pnl,"WIN","TP2 hit")
                return "WIN LONG "+coin+"\nProfit +"+N(pnl)+"\n"+cm
        else:
            if price>=t["sl"]:
                pnl=-(self.tot*0.01)*(t["lv"]/10)
                r="SR toot gaya ya News ulta."
                cm=self.cl(t,pnl,"LOSS",r)
                return "FAIL SHORT "+coin+"\nLoss "+N(pnl)+"\n"+r+"\n"+cm
            if price<=t["tp1"] and not t["tr"]:
                t["sl"]=t["en"]
                t["tr"]=True
                pp=(self.tot*0.01)*(t["lv"]/10)
                return "TP1 HIT "+coin+" SHORT SL Trail\nProfit +"+N(pp)+"\nSL Entry pe. Risk Free."
            if price<=t["tp2"]:
                pnl=(self.tot*0.01)*2*(t["lv"]/10)
                cm=self.cl(t,pnl,"WIN","TP2 hit")
                return "WIN SHORT "+coin+"\nProfit +"+N(pnl)+"\n"+cm
        return None
    def cl(self,t,pnl,res,reason):
        self.used-=t["fu"]
        self.bal+=pnl
        self.pnl+=pnl
        if res=="WIN":
            self.w+=1
        else:
            self.l+=1
        self.td.append({"coin":t["coin"],"side":t["side"],"pnl":pnl,"res":res,"reason":reason,"lv":t["lv"]})
        del self.op[t["coin"]]
        return "Bal "+N(self.bal)+" P&L "+N(self.pnl)+" W "+str(self.w)+" L "+str(self.l)
    def dy(self):
        if not self.td:
            return "DAILY REPORT - Aaj koi trade band nahi."
        tot=len(self.td)
        wins=[x for x in self.td if x["res"]=="WIN"]
        losses=[x for x in self.td if x["res"]=="LOSS"]
        m="DAILY REPORT\n"
        m+="Tot "+str(tot)+" W "+str(len(wins))+" L "+str(len(losses))+"\n"
        m+="Profit +"+N(sum([x['pnl'] for x in wins]))+" Loss "+N(sum([x['pnl'] for x in losses]))+"\n
