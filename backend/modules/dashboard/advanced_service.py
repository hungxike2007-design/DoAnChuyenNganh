"""Advanced, database-portable sales analytics."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
import math

from backend.config.db import get_db_connection


def _rows(sql: str, params=()):
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql, tuple(params))
        out = []
        for row in cur.fetchall():
            if isinstance(row, dict): out.append(row)
            elif hasattr(row, "keys"): out.append({k: row[k] for k in row.keys()})
            elif hasattr(row, "_mapping"): out.append(dict(row._mapping))
            else: out.append(dict(row))
        return out
    finally: conn.close()


def _sales_rows(user_id=None):
    sql="""SELECT o.id order_id, o.customer_id, o.order_date, o.net_amount,
        oi.product_id, oi.quantity, oi.unit_price, oi.cost_price, oi.total_price,
        p.name product_name, cat.name category_name, c.name customer_name, c.email customer_email, c.phone customer_phone, c.city, u.full_name salesperson, o.channel
        FROM orders o JOIN order_items oi ON oi.order_id=o.id
        LEFT JOIN products p ON p.id=oi.product_id
        LEFT JOIN categories cat ON cat.id=p.category_id
        LEFT JOIN customers c ON c.id=o.customer_id
        LEFT JOIN users u ON u.id=o.user_id WHERE LOWER(o.status)='completed'"""
    if user_id is not None: sql += " AND o.user_id=?"
    return _rows(sql,(user_id,) if user_id is not None else ())


def _dt(v):
    if isinstance(v, datetime): return v
    if isinstance(v, date): return datetime.combine(v, datetime.min.time())
    try: return datetime.fromisoformat(str(v).replace("Z", ""))
    except (TypeError, ValueError):
        for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
            try: return datetime.strptime(str(v)[:19], fmt)
            except ValueError: pass
    return None


def _period_bounds(year: int, period: str, month: int | None):
    if period == "month":
        if not month or not 1 <= month <= 12: raise ValueError("month phải từ 1 đến 12")
        start = date(year, month, 1)
        end = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    elif period == "quarter":
        q = month or 1
        if not 1 <= q <= 4: raise ValueError("quarter (truyền qua month) phải từ 1 đến 4")
        m = 1 + (q - 1) * 3
        start = date(year, m, 1)
        end = date(year + (m == 10), 1 if m == 10 else m + 3, 1)
    elif period == "year": start, end = date(year, 1, 1), date(year + 1, 1, 1)
    else: raise ValueError("period chỉ nhận month, quarter hoặc year")
    return start, end


def compare_period(year: int, period="month", month: int | None=None, user_id=None):
    start, end = _period_bounds(year, period, month)
    prev_start, prev_end = _period_bounds(year - 1, period, month)
    rows = _sales_rows(user_id)
    def agg(a, b):
        relevant = [r for r in rows if (d := _dt(r.get("order_date"))) and a <= d.date() < b]
        orders = {r["order_id"] for r in relevant}
        revenue = sum(float(r.get("net_amount") or 0) for r in relevant if r["order_id"] in orders)
        # net_amount repeats per line; count once per order
        order_rev = {}
        for r in relevant: order_rev[r["order_id"]] = float(r.get("net_amount") or 0)
        revenue = sum(order_rev.values())
        profit = sum((float(r.get("unit_price") or 0)-float(r.get("cost_price") or 0))*int(r.get("quantity") or 0) for r in relevant)
        return {"revenue": round(revenue,2), "gross_profit": round(profit,2), "orders":len(orders), "aov":round(revenue/len(orders),2) if orders else 0}
    current, previous = agg(start,end), agg(prev_start,prev_end)
    for key in current:
        current[key+"_growth_pct"] = round((current[key]-previous[key])*100/previous[key],2) if previous[key] else None
    return {"period":period,"current_range":[str(start),str(end-timedelta(days=1))],"previous_range":[str(prev_start),str(prev_end-timedelta(days=1))],"current":current,"previous":previous}


def pareto(entity="product",user_id=None):
    rows = _sales_rows(user_id)
    key = "product_id" if entity == "product" else "customer_id"
    label = "product_name" if entity == "product" else "customer_name"
    totals=defaultdict(float)
    labels={}
    for r in rows:
        k=r.get(key)
        if k is not None:
            totals[k]+=float(r.get("total_price") or (float(r.get("unit_price") or 0)*int(r.get("quantity") or 0)))
            labels[k]=r.get(label) or str(k)
    ordered=sorted(totals.items(),key=lambda x:x[1],reverse=True)
    grand=sum(v for _,v in ordered); cumulative=0; result=[]
    for k,v in ordered:
        cumulative+=v
        result.append({"id":k,"name":labels[k],"revenue":round(v,2),"share_pct":round(v*100/grand,2) if grand else 0,"cumulative_pct":round(cumulative*100/grand,2) if grand else 0})
    cut=next((i+1 for i,r in enumerate(result) if r["cumulative_pct"]>=80),len(result))
    return {"entity":entity,"total_revenue":round(grand,2),"contributors_to_80pct":cut,"contributors_share_pct":round(cut*100/len(result),2) if result else 0,"items":result}


def customer_metrics(user_id=None):
    rows=_sales_rows(user_id); grouped=defaultdict(lambda:{"dates":[],"orders":set(),"spend":0.0,"products":Counter(),"name":""})
    for r in rows:
        cid=r.get("customer_id")
        d=_dt(r.get("order_date"))
        if cid is None or not d: continue
        g=grouped[cid]; g["dates"].append(d);g["orders"].add(r["order_id"]);g["spend"]+=float(r.get("total_price") or 0);g["name"]=r.get("customer_name") or str(cid);g["email"]=r.get("customer_email");g["phone"]=r.get("customer_phone");g["city"]=r.get("city");g["products"][r.get("product_id")]+=int(r.get("quantity") or 0)
    today=datetime.now(); out=[]
    for cid,g in grouped.items():
        recency=max(0,(today-max(g["dates"])).days); freq=len(g["orders"]); monetary=g["spend"]
        out.append({"customer_id":cid,"customer_name":g["name"],"email":g.get("email"),"phone":g.get("phone"),"city":g.get("city"),"recency_days":recency,"frequency":freq,"monetary":round(monetary,2),"repeat_customer":freq>1,"products":set(g["products"]),"last_order_date":max(g["dates"]).date().isoformat()})
    # Quantile scores adapt to this store's distribution instead of fixed monetary thresholds.
    n=len(out)
    def qscore(value, values, reverse=False):
        # For recency, lower values should receive a higher score.
        rank=sum(1 for x in values if x>=value) if reverse else sum(1 for x in values if x<=value)
        return max(1,min(5,math.ceil(rank*5/max(1,n))))
    for c in out:
        rs=qscore(c["recency_days"],[x["recency_days"] for x in out],reverse=True)
        fs=qscore(c["frequency"],[x["frequency"] for x in out])
        ms=qscore(c["monetary"],[x["monetary"] for x in out])
        c.update({"r_score":rs,"f_score":fs,"m_score":ms,"rfm_score":rs+fs+ms})
        c["segment"]=("New" if c["frequency"]==1 and c["recency_days"]<=30 else "VIP" if rs>=4 and fs>=4 and ms>=4 else "Loyal" if fs>=4 and ms>=3 else "Potential" if rs>=4 and fs<=2 else "At-Risk" if rs<=2 and (fs>=3 or ms>=3) else "Lost" if rs<=2 and fs<=2 else "Need Attention")
    customers=len(out); repeat=sum(c["repeat_customer"] for c in out)
    lifetime_days=max(1,(today-min((min(g["dates"]) for g in grouped.values()),default=today)).days)
    total=sum(c["monetary"] for c in out)
    # Historical descriptive CLV proxy, not a forward-looking predictive model.
    segment_names=("VIP","Loyal","Potential","At-Risk","Lost","New","Need Attention")
    segments=[]
    for name in segment_names:
        members=[c for c in out if c["segment"]==name]
        if members: segments.append({"segment":name,"customer_count":len(members),"total_revenue":round(sum(c["monetary"] for c in members),2),"avg_spent":round(sum(c["monetary"] for c in members)/len(members),2)})
    clean_customers=[]
    for c in out:
        clean_customers.append({"id":c["customer_id"],"name":c["customer_name"],"email":c["email"],"phone":c["phone"],"city":c["city"],"segment":c["segment"],"recency_days":c["recency_days"],"frequency":c["frequency"],"monetary":c["monetary"],"r_score":c["r_score"],"f_score":c["f_score"],"m_score":c["m_score"],"rfm_score":c["rfm_score"],"total_spent":c["monetary"],"orders_count":c["frequency"],"last_order_date":c["last_order_date"]})
    return {"customer_count":customers,"repeat_customers":repeat,"repeat_rate_pct":round(repeat*100/customers,2) if customers else 0,"historical_revenue":round(total,2),"historical_clv_avg":round(total/customers,2) if customers else 0,"segments":segments,"segment_counts":{s:sum(c["segment"]==s for c in out) for s in segment_names},"customers":clean_customers}


def basket_analysis(min_support=0.02, min_confidence=0.1,user_id=None):
    rows=_sales_rows(user_id); baskets=defaultdict(set)
    names={}
    for r in rows:
        baskets[r["order_id"]].add(r["product_id"]); names[r["product_id"]]=r.get("product_name") or str(r["product_id"])
    n=len(baskets); singles=Counter(p for b in baskets.values() for p in b); pairs=Counter()
    for b in baskets.values():
        ps=sorted(p for p in b if p is not None)
        for i,a in enumerate(ps):
            for c in ps[i+1:]: pairs[(a,c)]+=1
    rules=[]
    for (a,b),count in pairs.items():
        support=count/n if n else 0
        if support<min_support: continue
        for left,right in ((a,b),(b,a)):
            conf=count/singles[left] if singles[left] else 0
            if conf>=min_confidence:
                lift=conf/(singles[right]/n) if n and singles[right] else 0
                rules.append({"antecedent":names[left],"consequent":names[right],"support_pct":round(support*100,2),"confidence_pct":round(conf*100,2),"lift":round(lift,3),"pair_orders":count})
    return {"order_count":n,"rules":sorted(rules,key=lambda x:(x["lift"],x["confidence_pct"]),reverse=True)[:100]}


def forecast_evaluation(history_days=180, horizon=14,user_id=None):
    rows=_sales_rows(user_id)
    # Aggregate net revenue once per order, because order totals repeat on every item row.
    order_day={}
    for r in rows:
        d=_dt(r.get("order_date"))
        if d: order_day[(d.date(),r["order_id"])]=float(r.get("net_amount") or 0)
    daily=defaultdict(float)
    for (d,_),v in order_day.items():daily[d]+=v
    end=date.today(); start=end-timedelta(days=history_days); series=[daily.get(start+timedelta(days=i),0) for i in range(history_days)]
    tests=min(horizon,max(7,len(series)//4)); actual=series[-tests:]; train=series[:-tests]
    models={"moving_average":[],"linear_regression":[]}
    ma_history=list(train)
    mean=sum(train)/len(train) if train else 0
    n=len(train);mx=(n-1)/2 if n else 0;my=mean;den=sum((i-mx)**2 for i in range(n));slope=sum((i-mx)*(v-my) for i,v in enumerate(train))/den if den else 0;intercept=my-slope*mx
    for j in range(tests):
        window=ma_history[-7:]
        ma_pred=sum(window)/len(window) if window else 0
        models["moving_average"].append(ma_pred)
        ma_history.append(ma_pred)
        models["linear_regression"].append(max(0,intercept+slope*(len(train)+j)))
    results={}
    for name,pred in models.items():
        errors=[abs(a-p) for a,p in zip(actual,pred)]
        valid_days=sum(a>0 for a in actual)
        mape=sum(e/a*100 for e,a in zip(errors,actual) if a>0)/valid_days if valid_days else None
        results[name]={"mape_pct":round(mape,2) if mape is not None else None,"mae":round(sum(errors)/len(errors),2) if errors else 0,"evaluation_days":tests,"nonzero_actual_days":valid_days}
    available=[k for k in results if results[k]["mape_pct"] is not None]
    best=min(available,key=lambda k:results[k]["mape_pct"]) if available else None
    return {"history_days":history_days,"holdout_days":tests,"models":results,"best_model":best,"note":"MAPE chỉ tính các ngày có doanh thu thực tế > 0; đánh giá backtest trên dữ liệu lịch sử."}


def what_if(price_change_pct: float,user_id=None):
    rows=_sales_rows(user_id); elasticity=defaultdict(list)
    by_product=defaultdict(list)
    for r in rows: by_product[r.get("product_id")].append(r)
    baseline_revenue=baseline_profit=sim_revenue=sim_profit=0.0; used=0; skipped=0; estimates=[]
    delta=price_change_pct/100
    for pid,items in by_product.items():
        points=[(float(x.get("unit_price") or 0),int(x.get("quantity") or 0)) for x in items if float(x.get("unit_price") or 0)>0 and int(x.get("quantity") or 0)>0]
        lx=[math.log(p) for p,q in points];ly=[math.log(q) for p,q in points]
        if len(set(lx))>=2:
            mx=sum(lx)/len(lx);my=sum(ly)/len(ly);den=sum((x-mx)**2 for x in lx);e=sum((x-mx)*(y-my) for x,y in zip(lx,ly))/den if den else None
        else:e=None
        if e is None or not math.isfinite(e): skipped+=1;continue
        used+=1
        estimates.append({"product_id":pid,"product_name":items[0].get("product_name"),"elasticity":round(e,3),"recommendation":"Thử giảm giá nhỏ và đo lại doanh thu; cầu nhạy với giá" if e < -1 else "Có thể thử tăng giá thận trọng; cầu ít nhạy với giá"})
        for r in items:
            q=int(r.get("quantity") or 0);p=float(r.get("unit_price") or 0);c=float(r.get("cost_price") or 0)
            nq=q*max(0,1+delta)**e; np=p*(1+delta)
            baseline_revenue+=p*q;baseline_profit+=(p-c)*q;sim_revenue+=np*nq;sim_profit+=(np-c)*nq
    return {"price_change_pct":price_change_pct,"products_with_estimated_elasticity":used,"products_skipped":skipped,"elasticity_estimates":estimates[:50],"baseline_revenue":round(baseline_revenue,2),"simulated_revenue":round(sim_revenue,2),"revenue_change":round(sim_revenue-baseline_revenue,2),"baseline_gross_profit":round(baseline_profit,2),"simulated_gross_profit":round(sim_profit,2),"gross_profit_change":round(sim_profit-baseline_profit,2),"note":"Ước lượng log(quantity) theo log(unit_price) từ các dòng lịch sử có biến thiên giá; sản phẩm thiếu biến thiên giá bị loại. Gợi ý là định hướng thử nghiệm, không phải giá tối ưu chắc chắn."}


def revenue_threshold(threshold: float, period="month",user_id=None):
    today=date.today(); start=date(today.year,today.month,1) if period=="month" else date(today.year,1,1)
    rows=_sales_rows(user_id); order_rev={}
    for r in rows:
        d=_dt(r.get("order_date"))
        if d and start<=d.date()<=today:order_rev[r["order_id"]]=float(r.get("net_amount") or 0)
    rev=sum(order_rev.values())
    return {"period":period,"start":str(start),"revenue":round(rev,2),"threshold":threshold,"below_threshold":rev<threshold,"message":"Doanh thu dưới ngưỡng" if rev<threshold else "Doanh thu đạt ngưỡng"}


def allocate_marketing_budget(total_budget: float, user_id=None, months=6):
    today=date.today(); month_index=today.year*12+today.month-1-months+1; start_month=date(month_index//12,month_index%12+1,1)
    rows=_sales_rows(user_id); by_channel=defaultdict(lambda:{"revenue":0.0,"profit":0.0,"orders":set()})
    for r in rows:
        d=_dt(r.get("order_date"))
        if not d or d.date()<start_month: continue
        channel=r.get("channel") or "Khác";g=by_channel[channel]
        g["revenue"]+=float(r.get("total_price") or 0);g["profit"]+=(float(r.get("unit_price") or 0)-float(r.get("cost_price") or 0))*int(r.get("quantity") or 0);g["orders"].add(r.get("order_id"))
    conn=get_db_connection()
    try:
        cur=conn.cursor(); cutoff=start_month.strftime("%Y-%m")
        sql="SELECT channel, COALESCE(SUM(marketing_expense),0) marketing_spend FROM financial_expenses WHERE month_year>=?"
        params=[cutoff]
        if user_id is not None: sql+=" AND COALESCE(updated_by,0)=?";params.append(user_id)
        sql+=" GROUP BY channel";cur.execute(sql,tuple(params))
        spends={str(r.get("channel") or "All"):float(r.get("marketing_spend") or 0) for r in cur.fetchall()}
    finally: conn.close()
    channels=[]
    for name,g in by_channel.items():
        spend=spends.get(name,0.0);eff=g["profit"]/spend if spend>0 else None
        channels.append({"channel":name,"revenue":round(g["revenue"],2),"gross_profit":round(g["profit"],2),"orders":len(g["orders"]),"historical_marketing_spend":round(spend,2),"gross_profit_per_ad_dollar":round(eff,3) if eff is not None else None})
    has_spend=any(c["historical_marketing_spend"]>0 for c in channels)
    if has_spend:
        # Use positive profit per ad dollar; if a channel lacks ad history, blend in revenue share as a conservative prior.
        for c in channels:c["weight"]=max(0,c["gross_profit_per_ad_dollar"] or 0)
        if sum(c["weight"] for c in channels)==0:
            for c in channels:c["weight"]=max(0,c["gross_profit"])
        basis="lợi nhuận gộp trên chi phí Ads lịch sử; dự phòng theo lợi nhuận nếu thiếu hiệu suất dương"
    else:
        for c in channels:c["weight"]=max(0,c["gross_profit"])
        basis="tỷ trọng lợi nhuận gộp lịch sử vì chưa có chi phí Ads theo kênh"
    weight_total=sum(c["weight"] for c in channels)
    for c in channels:c["recommended_budget"]=round(total_budget*c["weight"]/weight_total,2) if weight_total else 0
    return {"budget":round(total_budget,2),"history_months":months,"allocation_basis":basis,"has_channel_ad_spend_history":has_spend,"channels":sorted(channels,key=lambda c:c["recommended_budget"],reverse=True),"note":"Đây là phân bổ gợi ý từ lợi nhuận/chi phí lịch sử, chưa kiểm soát nhân quả hay mức bão hòa quảng cáo."}


def customer_recommendations(customer_id: int, limit=5,user_id=None):
    rows=_sales_rows(user_id); bought=set(); co=Counter(); names={}
    baskets=defaultdict(set)
    for r in rows:
        if r.get("customer_id")==customer_id:bought.add(r.get("product_id"))
        baskets[r["order_id"]].add(r.get("product_id"));names[r.get("product_id")]=r.get("product_name")
    for b in baskets.values():
        for p in b:
            if p in bought:
                co.update(x for x in b if x not in bought and x is not None)
    return {"customer_id":customer_id,"recommendations":[{"product_id":pid,"product_name":names.get(pid),"co_purchase_count":n} for pid,n in co.most_common(limit)]}


def breakdown(dimension="channel",user_id=None):
    fields={"channel":"channel","category":"category_name","city":"city","employee":"salesperson","product":"product_name"}
    if dimension not in fields: raise ValueError("dimension không hợp lệ")
    rows=_sales_rows(user_id); groups=defaultdict(lambda:{"orders":set(),"revenue":0.0,"profit":0.0})
    for r in rows:
        label=r.get(fields[dimension]) or "Khác";g=groups[label];g["orders"].add(r.get("order_id"))
        g["revenue"]+=float(r.get("total_price") or (float(r.get("unit_price") or 0)*int(r.get("quantity") or 0)))
        g["profit"]+=(float(r.get("unit_price") or 0)-float(r.get("cost_price") or 0))*int(r.get("quantity") or 0)
    result=[{"name":name,"revenue":round(g["revenue"],2),"gross_profit":round(g["profit"],2),"orders":len(g["orders"])} for name,g in groups.items()]
    return sorted(result,key=lambda x:x["revenue"],reverse=True)
