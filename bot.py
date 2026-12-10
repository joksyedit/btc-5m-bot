import requests, os, datetime

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
TOTAL_FUND = 7000.0
BASE_LEVERAGE = 10
TRADE_COINS = [("BTCUSDT","BTC"),("ETHUSDT","ETH"),("PAXGUSDT","GOLD")]

def send(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": CHAT_ID, "text": msg}, timeout=15)
    except Exception as e:
        print("Telegram Error:", e)

def get_json(path):
    bases = ["https://data-api.binance.vision","https://api.binance.us","https://api.binance.com"]
    headers = {"User-Agent":"Mozilla/5.0","Accept":"application/json"}
    for base in bases:
        try:
            resp = requests.get(base+path, headers=headers, timeout=15)
            data = resp.json()
            if isinstance(data, dict) and "code" in data:
                continue
            return data
        except Exception:
            continue
    return None

def get_ema(closes, period=5):
    out=[]
    ema=closes[0]
    k=2/(period+1)
    for c in closes:
        ema=c*k+ema*(1-k)
        out.append(ema)
    return out

def pa_detail(o,c,h,l,po,pc):
    body=abs(c-o)
    upper=h-max(o,c)
    lower=min(o,c)-l
    total=h-l
    if total==0:
        return ("Normal",0,"Normal Candle")
    if c>o and pc<po and c>po and o<pc:
        return ("BULLISH_ENGULFING",90,"BULLISH ENGULFING - Bahut Strong LONG")
    if c<o and pc>po and c<po and o>pc:
        return ("BEARISH_ENGULFING",90,"BEARISH ENGULFING - Bahut Strong SHORT")
    if lower>body*2 and upper<body*0.5 and c>o:
        return ("HAMMER",80,"HAMMER - Support pe Buyer aa gaye")
    if upper>body*2 and lower<body*0.5 and c<o:
        return ("SHOOTING_STAR",80,"SHOOTING STAR - Resistance pe Seller aa gaye")
    if body>total*0.7:
        return ("STRONG_BODY",70,"STRONG BODY - Momentum tez hai")
    if body<total*0.2:
        return ("DOJI",20,"DOJI - Confusion hai")
    if c>o:
        return ("BULLISH",50,"Halki Bullish Candle")
    return ("BEARISH",50,"Halki Bearish Candle")

def get_news():
    now_utc=datetime.datetime.utcnow()
    now_ist=now_utc+datetime.timedelta(hours=5,minutes=30)
    hour=now_ist.hour
    if hour in [20,21,22,23,0]:
        return ("HIGH_VOLATILITY","NEWS ALERT: Abhi Fed Speaker / High Impact News ka time hai (8 PM - 1 AM). Nayi Entry mat lo.")
    if hour in [12,13]:
        return ("MEDIUM_VOLATILITY","NEWS: Dopahar 12:30 PM UK GDP / US Data ka time hai. Volatility aayegi.")
    return ("NORMAL","NEWS: Koi badi High Impact News abhi nahi hai.")

class PaperTrader:
    def __init__(self,total):
        self.total=total
        self.balance=total
        self.used=0.0
        self.open_trades={}
        self.today_trades=[]
        self.daily_pnl=0.0
        self.win=0
        self.loss=0
    def available(self):
        return self.total-self.used
    def decide_leverage(self,score,trend_strong,news_status):
        lev=BASE_LEVERAGE
        reasons=[]
        if score>=90:
            lev=20
            reasons.append("Engulfing Strong Signal isliye 10x -> 20x")
        elif score>=80:
            lev=15
            reasons.append("Hammer / Shooting Star isliye 10x -> 15x")
        elif score>=70:
            lev=12
            reasons.append("Strong Body isliye 10x -> 12x")
        else:
            reasons.append("Normal Signal isliye 10x hi rakha")
        if trend_strong:
            lev=min(lev+5,25)
            reasons.append("Trend + S/R dono saath me hain isliye +5x")
        if news_status=="HIGH_VOLATILITY":
            lev=5
            reasons.append("High Volatility News hai isliye Leverage ghata ke 5x kiya")
        return lev," | ".join(reasons)
    def open_trade(self,coin,side,entry,sl,tp1,tp2,qty,fund_used,lev,lev_reason,pa_text,sr_level,news_text):
        if coin in self.open_trades:
            return coin+" ka trade pehle se khula hai"
        self.used+=fund_used
        trade={"coin":coin,"side":side,"entry":entry,"sl":sl,"tp1":tp1,"tp2":tp2,"qty":qty,"fund_used":fund_used,"lev":lev,"lev_reason":lev_reason,"pa_text":pa_text,"sr_level":sr_level,"news_text":news_text,"status":"OPEN","trail_done":False}
        self.open_trades[coin]=trade
        msg="PAPER TRADE OPEN - "+coin+" "+side+" - "+str(lev)+"x LEVERAGE\n"
        msg+="Entry: "+f"{entry:.2f}"+" | SL: "+f"{sl:.2f}"+" | TP1: "+f"{tp1:.2f}"+" | TP2: "+f"{tp2:.2f}"+"\n"
        msg+="Fund Used: "+f"{fund_used:.0f}"+" Rs | Bacha: "+f"{self.available():.0f}"+" Rs / "+f"{self.total:.0f}"+" Rs | Qty: "+f"{qty:.4f}"+"\n"
        msg+="Leverage Reason: "+lev_reason+"\n"
        msg+="Price Action: "+pa_text+"\n"
        msg+="S/R Level: "+f"{sr_level:.2f}"+" pe price aake react kiya tabhi Entry li\n"
        msg+=news_text
        return msg
    def check_open(self,coin,price):
        if coin not in self.open_trades:
            return None
        t=self.open_trades[coin]
        side=t["side"]
        if side=="LONG":
            if price<=t["sl"]:
                pnl=-(self.total*0.01)*(t["lev"]/10)
                reason=self.analyze_fail(t)
                close_msg=self._close(t,pnl,"LOSS",reason)
                return "TRADE FAIL - "+coin+" LONG - SL HIT\nEntry: "+f"{t['entry']:.2f}"+" | SL: "+f"{t['sl']:.2f}"+" | Exit: "+f"{price:.2f}"+"\nLoss: "+f"{pnl:.0f}"+" Rs | Leverage: "+str(t["lev"])+"x\nFail Reason: "+reason+"\n"+close_msg
            if price>=t["tp1"] and not t["trail_done"]:
                t["sl"]=t["entry"]
                t["trail_done"]=True
                partial=(self.total*0.01)*(t["lev"]/10)
                return "TP1 HIT - "+coin+" LONG - SL TRAIL HO GAYA\nPrice: "+f"{price:.2f}"+" | TP1: "+f"{t['tp1']:.2f}"+" hit hua\nProfit Book: +"+f"{partial:.0f}"+" Rs (Half)\nSL ab Entry "+f"{t['entry']:.2f}"+" pe Trail ho gaya - Ab trade Risk Free hai\nTP2 ka wait karo: "+f"{t['tp2']:.2f}"
            if price>=t["tp2"]:
                pnl=(self.total*0.01)*2*(t["lev"]/10)
                close_msg=self._close(t,pnl,"WIN","TP2 hit, Trend + Price Action + S/R sab sahi tha")
                return "TRADE WIN - "+coin+" LONG - TP2 HIT\nEntry: "+f"{t['entry']:.2f}"+" | TP2: "+f"{t['tp2']:.2f}"+" | Exit: "+f"{price:.2f}"+"\nProfit: +"+f"{pnl:.0f}"+" Rs | Leverage: "+str(t["lev"])+"x\n"+close_msg
        else:
            if price>=t["sl"]:
                pnl=-(self.total*0.01)*(t["lev"]/10)
                reason=self.analyze_fail(t)
                close_msg=self._close(t,pnl,"LOSS",reason)
                return "TRADE FAIL - "+coin+" SHORT - SL HIT\nEntry: "+f"{t['entry']:.2f}"+" | SL: "+f"{t['sl']:.2f}"+" | Exit: "+f"{price:.2f}"+"\nLoss: "+f"{pnl:.0f}"+" Rs | Leverage: "+str(t["lev"])+"x\nFail Reason: "+reason+"\n"+close_msg
            if price<=t["tp1"] and not t["trail_done"]:
                t["sl"]=t["entry"]
                t["trail_done"]=True
                partial=(self.total*0.01)*(t["lev"]/10)
                return "TP1 HIT - "+coin+" SHORT - SL TRAIL HO GAYA\nPrice: "+f"{price:.2f}"+" | TP1: "+f"{t['tp1']:.2f}"+" hit hua\nProfit Book: +"+f"{partial:.0f}"+" Rs (Half)\nSL ab Entry "+f"{t['entry']:.2f}"+" pe Trail ho gaya - Ab trade Risk Free hai\nTP2 ka wait karo: "+f"{t['tp2']:.2f}"
            if price<=t["tp2"]:
                pnl=(self.total*0.01)*2*(t["lev"]/10)
                close_msg=self._close(t,pnl,"WIN","TP2 hit, Trend + Price Action + S/R sab sahi tha")
                return "TRADE WIN - "+coin+" SHORT - TP2 HIT\nEntry: "+f"{t['entry']:.2f}"+" | TP2: "+f"{t['tp2']:.2f}"+" | Exit: "+f"{price:.2f}"+"\nProfit: +"+f"{pnl:.0f}"+" Rs | Leverage: "+str(t["lev"])+"x\n"+close_msg
        return None
    def _close(self,t,pnl,result,reason):
        self.used-=t["fund_used"]
        self.balance+=pnl
        self.daily_pnl+=pnl
        if result=="WIN":
            self.win+=1
        else:
            self.loss+=1
        self.today_trades.append({"coin":t["coin"],"side":t["side"],"entry":t["entry"],"pnl":pnl,"result":result,"reason":reason,"lev":t["lev"],"pa":t["pa_text"]})
        del self.open_trades[t["coin"]]
        return "Balance: "+f"{self.balance:.0f}"+" Rs | Aaj ka P&L: "+f"{self.daily_pnl:+.0f}"+" Rs | Win: "+str(self.win)+" | Loss: "+str(self.loss)
    def analyze_fail(self,t):
        if "High Volatility" in t["news_text"]:
            return "News ke wajah se fail hua - High Volatility News me price ulta chala gaya, S/R toot gaya."
        if "HAMMER" in t["pa_text"] or "ENGULFING" in t["pa_text"]:
            return "Price Action fail hua - Hammer / Engulfing ke baad bhi Buyer/Seller tik nahi paye, S/R fake breakout tha."
        return "S/R level toot gaya - Support/Resistance hold nahi kar paya, Trend ulta ho gaya."
    def daily_report(self):
        if not self.today_trades:
            return "DAILY PAPER TRADING REPORT - Aaj koi trade band nahi hua. Open Trade: "+str(list(self.open_trades.keys()))
        total=len(self.today_trades)
        wins=[x for x in self.today_trades if x["result"]=="WIN"]
        losses=[x for x in self.today_trades if x["result"]=="LOSS"]
        msg="DAILY PAPER TRADING REPORT - AAJ KA HISAB\n"
        msg+="Total Trade: "+str(total)+" | Win: "+str(len(wins))+" | Loss: "+str(len(losses))+" | Win Rate: "+f"{len(wins)/total*100:.0f}"+"%\n"
        msg+="Total Profit: +"+f"{sum([x['pnl'] for x in wins]):.0f}"+" Rs\n"
        msg+="Total Loss: "+f"{sum([x['pnl'] for x in losses]):.0f}"+" Rs\n"
        msg+="Net P&L: "+f"{self.daily_pnl:+.0f}"+" Rs\n"
        msg+="Balance: "+f"{self.balance:.0f}"+" Rs / "+f"{self.total:.0f}"+" Rs\n\n"
        msg+="--- KAUN SI TRADE CHALI ---\n"
        for x in wins:
            msg+="WIN "+x["coin"]+" "+x["side"]+" "+str(x["lev"])+"x - +"+f"{x['pnl']:.0f}"+" Rs - "+x["reason"]+"\n"
        msg+="\n--- KAUN SI TRADE FAIL HUYI AUR KYUN ---\n"
        for x in losses:
            msg+="LOSS "+x["coin"]+" "+x["side"]+" "+str(x["lev"])+"x - "+f"{x['pnl']:.0f}"+" Rs - Fail Reason: "+x["reason"]+"\n"
        if len(losses)>len(wins):
            msg+="\nKAL KE LIYE SEEKH: Aaj zyada fail huye - Kal News time me Entry mat lo, sirf Strong Engulfing / Hammer pe hi Entry lo."
        else:
            msg+="\nKAL KE LIYE SEEKH: Aaj system sahi chala - Wahi strategy kal bhi rakho, Leverage sirf Strong Signal pe hi badhao."
        return msg

def check_sr(symbol,display,trader):
    r=get_json(f"/api/v3/klines?symbol={symbol}&interval=1h&limit=100")
    if not isinstance(r,list) or len(r)<20:
        return None
    closes=[float(x[4]) for x in r]
    highs=[float(x[2]) for x in r]
    lows=[float(x[3]) for x in r]
    price=closes[-1]
    ema5=get_ema(closes,5)[-1]
    ema20=get_ema(closes,20)[-1]
    sup1=max([x for x in lows[-30:] if x<price], default=min(lows[-20:]))
    res1=min([x for x in highs[-30:] if x>price], default=max(highs[-20:]))
    last_o=float(r[-1][1]); last_c=float(r[-1][4]); last_h=float(r[-1][2]); last_l=float(r[-1][3])
    prev_o=float(r[-2][1]); prev_c=float(r[-2][4])
    pa_type,pa_score,pa_text=pa_detail(last_o,last_c,last_h,last_l,prev_o,prev_c)
    trend_strong=(price>ema5 and ema5>ema20) or (price<ema5 and ema5<ema20)
    news_status,news_text=get_news()
    check_msg=trader.check_open(display,price)
    if check_msg:
        return check_msg
    dist_sup=abs(price-sup1)/price
    dist_res=abs(price-res1)/price
    at_sr=None
    sr_level=None
    if dist_sup<0.003:
        at_sr="SUPPORT"; sr_level=sup1
    elif dist_res<0.003:
        at_sr="RESISTANCE"; sr_level=res1
    if not at_sr:
        return None
    side=None
    entry=None; sl=None
    if at_sr=="SUPPORT" and pa_type in ["HAMMER","BULLISH_ENGULFING","STRONG_BODY"] and last_c>last_o:
        side="LONG"; entry=last_h; sl=last_l
    elif at_sr=="RESISTANCE" and pa_type in ["SHOOTING_STAR","BEARISH_ENGULFING","STRONG_BODY"] and last_c<last_o:
        side="SHORT"; entry=last_l; sl=last_h
    else:
        return "S/R ALERT - "+display+" "+at_sr+" PE AA GAYA, PAR ENTRY NAHI LI\nPrice: "+f"{price:.2f}"+" | "+at_sr+": "+f"{sr_level:.2f}"+"\nPrice Action: "+pa_text+"\nReason: S/R pe price aaya hai par Price Action ne confirm nahi kiya. Hammer / Engulfing banne ka wait karo.\n"+news_text
    risk=abs(entry-sl) if entry!=sl else price*0.005
    tp1=entry+risk if side=="LONG" else entry-risk
    tp2=entry+risk*2 if side=="LONG" else entry-risk*2
    lev,lev_reason=trader.decide_leverage(pa_score,trend_strong,news_status)
    avail=trader.available()
    if avail<=0:
        return "Entry mili par Fund khatam hai - Bacha: "+f"{avail:.0f}"+" Rs"
    risk_amt=TOTAL_FUND*0.01*(lev/10)
    qty=risk_amt/risk if risk else 0
    fund_used=(qty*entry)/lev
    if fund_used>avail*0.4 and len(trader.open_trades)>0:
        fund_used=avail*0.4
        qty=fund_used*lev/entry if entry else 0
    if news_status=="HIGH_VOLATILITY" and pa_score<90:
        return "S/R ALERT - "+display+" "+at_sr+" PE HAI + STRONG SIGNAL BHI HAI, PAR NEWS KE WAJAH SE ENTRY ROKI\nPrice: "+f"{price:.2f}"+" | "+at_sr+": "+f"{sr_level:.2f}"+"\nPrice Action: "+pa_text+"\n"+news_text+"\nHuman jaisa decision: News time me Entry lena risky hai."
    alert="S/R + PRICE ACTION + NEWS - ENTRY CONFIRM\n"+display+" "+at_sr+" ("+f"{sr_level:.2f}"+") pe aake "+pa_text+"\nTrend: "+("UPTREND" if price>ema5 else "DOWNTREND")+" | 5 EMA: "+f"{ema5:.2f}"+" | 20 EMA: "+f"{ema20:.2f}"+"\n"+news_text+"\n"
    trade_msg=trader.open_trade(display,side,entry,sl,tp1,tp2,qty,fund_used,lev,lev_reason,pa_text,sr_level,news_text)
    return alert+"\n"+trade_msg

def full_analysis(symbol,display,interval,label,trader):
    r=get_json(f"/api/v3/klines?symbol={symbol}&interval={interval}&limit=100")
    if not isinstance(r,list) or len(r)<20:
        return display+" "+label+": Data nahi mila"
    closes=[float(x[4]) for x in r]
    highs=[float(x[2]) for x in r]
    lows=[float(x[3]) for x in r]
    price=closes[-1]
    ema5=get_ema(closes,5)[-1]
    ema20=get_ema(closes,20)[-1]
    sup1=max([x for x in lows[-30:] if x<price], default=min(lows[-20:]))
    sup2=min(lows)
    res1=min([x for x in highs[-30:] if x>price], default=max(highs[-20:]))
    res2=max(highs)
    last_o=float(r[-1][1]); last_c=float(r[-1][4]); last_h=float(r[-1][2]); last_l=float(r[-1][3])
    prev_o=float(r[-2][1]); prev_c=float(r[-2][4])
    _,_,pa_text=pa_detail(last_o,last_c,last_h,last_l,prev_o,prev_c)
    _,news_text=get_news()
    if price>ema5 and ema5>ema20:
        trend="UPTREND"
    elif price<ema5 and ema5<ema20:
        trend="DOWNTREND"
    else:
        trend="SIDEWAYS"
    open_side=trader.open_trades.get(display,{}).get("side","Koi nahi")
    out="--- "+display+" - "+label+" [TRADE] ---\n"
    out+="Price: "+f"{price:.2f}"+" | Trend: "+trend+"\n"
    out+="5 EMA: "+f"{ema5:.2f}"+" | 20 EMA: "+f"{ema20:.2f}"+"\n"
    out+="Price Action: "+pa_text+"\n"
    out+="Support: S1 "+f"{sup1:.2f}"+" | S2 "+f"{sup2:.2f}"+"\n"
    out+="Resistance: R1 "+f"{res1:.2f}"+" | R2 "+f"{res2:.2f}"+"\n"
    out+=news_text+"\n"
    out+="Open Trade: "+open_side+" | Balance: "+f"{trader.balance:.0f}"+" Rs | Bacha Fund: "+f"{trader.available():.0f}"+" Rs\n"
    return out

try:
    now_utc=datetime.datetime.utcnow()
    now_ist=now_utc+datetime.timedelta(hours=5,minutes=30)
    hour=now_ist.hour
    minute=now_ist.minute
    trader=PaperTrader(TOTAL_FUND)
    sr_msgs=[]
    for sym,disp in TRADE_COINS:
        m=check_sr(sym,disp,trader)
        if m:
            sr_msgs.append(m)
    if sr_msgs:
        msg="\n\n".join(sr_msgs)
        print(msg)
        send(msg)
    elif hour==23 and minute<10:
        msg=trader.daily_report()
        print(msg)
        send(msg)
    elif hour==9 and minute<10:
        msg="DAILY FULL ANALYSIS - "+now_ist.strftime("%d %b %Y, %I:%M %p")+" IST\n1D - Sirf BTC ETH GOLD\n\n"
        for sym,disp in TRADE_COINS:
            msg+=full_analysis(sym,disp,"1d","1 DAY",trader)+"\n"
        print(msg)
        send(msg)
    elif hour in [1,5,9,13,17,21] and minute<10:
        msg="4H FULL ANALYSIS - "+now_ist.strftime("%I:%M %p")+" IST\n4H - Sirf BTC ETH GOLD\n\n"
        for sym,disp in TRADE_COINS:
            msg+=full_analysis(sym,disp,"4h","4 HOUR",trader)+"\n"
        print(msg)
        send(msg)
    elif minute<10:
        msg="1H FULL ANALYSIS - "+now_ist.strftime("%I:%M %p")+" IST\n1H - Sirf BTC ETH GOLD\n\n"
        for sym,disp in TRADE_COINS:
            msg+=full_analysis(sym,disp,"1h","1 HOUR",trader)+"\n"
        print(msg)
        send(msg)
    else:
        print("Is run me koi Full Analysis nahi - sirf S/R + Paper Trade check hua")
except Exception as e:
    print("Error:", e)
    send("Bot Error: "+str(e))
