import streamlit as st
import random, pyotp, qrcode
from io import BytesIO
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import pandas as pd
from supabase import create_client
st.set_page_config(page_title="GateGuard",page_icon="🛡️",layout="centered",initial_sidebar_state="collapsed")
APP_NAME=st.secrets.get("APP_NAME","GateGuard")
ESTATE_NAME=st.secrets.get("ESTATE_NAME","PLANTATION ESTATE")
VISITOR_HOURS=int(st.secrets.get("VISITOR_CODE_HOURS",4))
PIN_LENGTH=int(st.secrets.get("PIN_LENGTH",4))
st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
#MainMenu,header,footer{visibility:hidden}
*{font-family:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif !important}
[data-testid="stIconMaterial"],.material-symbols-rounded,.material-symbols-outlined{font-family:'Material Symbols Rounded','Material Symbols Outlined' !important}
.stApp{background:linear-gradient(180deg,#eef7f1,#ffffff)}
.block-container{max-width:430px;width:100%;padding:14px 14px 40px;margin:auto}
@media(max-width:430px){.block-container{max-width:100%;padding:10px 10px 32px}.bigcode .code{font-size:36px;letter-spacing:7px}}
.hero{background:linear-gradient(135deg,#052e22,#0a6b45);color:#fff;padding:16px;border-radius:22px;margin:8px 0 12px;box-shadow:0 12px 28px rgba(5,46,34,.28)}
.hero small{opacity:.85;letter-spacing:.1em;text-transform:uppercase;font-size:11px;font-weight:700}
.hero h2{color:#fff;margin:3px 0;font-size:23px;font-weight:800}
.hero p{margin:0;opacity:.92;font-size:14px}
.bigcode{background:#e9f7ee;border:2px dashed #22c55e;border-radius:20px;text-align:center;padding:12px 8px;margin:10px 0}
.bigcode .code{font-size:40px;font-weight:800;letter-spacing:4px;color:#052e22}
.allow{background:#ecfdf3;border:2px solid #22c55e;border-radius:22px;text-align:center;padding:22px 14px;margin:16px 0}
.allow h2{color:#15803d;margin:0;font-size:36px;font-weight:800}
.deny{background:#fef2f2;border:2px solid #ef4444;border-radius:22px;text-align:center;padding:22px 14px;margin:16px 0}
.deny h2{color:#dc2626;margin:0;font-size:36px;font-weight:800}
div.stButton>button,div.stFormSubmitButton>button,div.stDownloadButton>button{width:100%;min-height:50px;background:linear-gradient(135deg,#0a6b45,#052e22);color:#fff;border:0;border-radius:15px;font-weight:800;font-size:16px}
div.stButton>button:hover{background:#052e22;color:#fff}
input{border-radius:13px!important;min-height:48px;font-size:16px!important}
[data-testid="stMetric"]{background:#fff;padding:12px 6px;border-radius:17px;border:1px solid #d9eadf;text-align:center;box-shadow:0 4px 14px rgba(0,0,0,.05)}
[data-testid="stMetricValue"]{font-size:24px;font-weight:800;color:#052e22}
img{border-radius:14px}
</style>""",unsafe_allow_html=True)
def greeting():
    hour=datetime.now(ZoneInfo("Africa/Lagos")).hour
    if 5 <= hour < 12: return "Good morning"
    if 12 <= hour < 17: return "Good afternoon"
    if 17 <= hour < 22: return "Good evening"
    return "Good night"
def hero(k,t,s): st.markdown(f'<div class="hero"><small>{k}</small><h2>{t}</h2><p>{s}</p></div>',unsafe_allow_html=True)
def big_code(code,label,note=None):
    note=note or f"Valid {VISITOR_HOURS} hours • Single use"
    st.markdown(f'<div class="bigcode"><div>{label}</div><div class="code">{code}</div><div>{note}</div></div>',unsafe_allow_html=True)
@st.cache_resource
def get_supabase(): return create_client(st.secrets["SUPABASE_URL"],st.secrets["SUPABASE_KEY"])
try: supabase=get_supabase()
except Exception as e: st.error("Could not connect to Supabase. Check .streamlit/secrets.toml"); st.write(e); st.stop()
def make_qr(text):
    img=qrcode.make(text); b=BytesIO(); img.save(b,format="PNG"); return b.getvalue()
def show_photo(url,caption):
    if url:
        c1,c2,c3=st.columns([1,2,1])
        with c2: st.image(url,width=220,caption=caption)
    else: st.warning("⚠️ No resident photo on file. Check ID manually.")
def upload_photo(resident_id,uploaded):
    ext=uploaded.name.rsplit(".",1)[-1].lower()
    path=f"{resident_id}.{ext}"
    supabase.storage.from_("resident-photos").upload(path,uploaded.getvalue(),{"content-type":uploaded.type,"upsert":"true"})
    url=supabase.storage.from_("resident-photos").get_public_url(path)
    supabase.table("residents").update({"photo_url":url}).eq("id",resident_id).execute()
    return url
def add_log(t,flat,visitor,guard,result):
    supabase.table("gate_logs").insert({"code_type":t,"flat_no":flat,"visitor_name":visitor,"checked_by":guard,"result":result}).execute()
st.markdown(f"## 🛡️ {APP_NAME}")
st.caption(f"{ESTATE_NAME} SECURITY • Gate Security System")
view=st.query_params.get("view","resident").lower()
role={"resident":"Resident","security":"Security","admin":"Admin"}.get(view,"Resident")
if role=="Resident":
    if "resident" not in st.session_state:
        hero("Resident","Welcome home","Create & share visitor codes")
        phone=st.text_input("Phone number").strip(); pin=st.text_input("PIN",type="password").strip()
        if st.button("Login"):
            r=supabase.table("residents").select("*").eq("phone",phone).eq("pin",pin).eq("is_active",True).execute()
            if r.data: st.session_state.resident=r.data[0]; st.rerun()
            else: st.error("Wrong phone or PIN")
        st.caption("Forgot PIN? Contact estate Admin to reset it.")
    else:
        resident=st.session_state.resident
        # Refresh from Supabase so old session data cannot cause KeyError
        fresh=supabase.table("residents").select("*").eq("id",resident.get("id")).eq("is_active",True).execute().data if resident.get("id") else []
        if fresh:
            resident=fresh[0]; st.session_state.resident=resident
        else:
            del st.session_state.resident; st.rerun()
        hero(greeting(),resident.get("name","Resident"),f"Flat {resident.get('flat_no','')} • Resident")
        tab1,tab2,tab3=st.tabs(["👥 Visitor","🔳 My QR","⚙️ PIN"])
        with tab1:
            visitor=st.text_input("Visitor name",placeholder="Visitor full name")
            if st.button("Generate Visitor Code"):
                if visitor.strip():
                    for attempt in range(5):
                        code=str(random.randint(100000,999999)); exp=datetime.now(timezone.utc)+timedelta(hours=VISITOR_HOURS)
                        try:
                            supabase.table("visitor_codes").insert({"resident_id":resident["id"],"visitor_name":visitor.strip(),"flat_no":resident["flat_no"],"host_name":resident["name"],"code":code,"status":"active","expires_at":exp.isoformat()}).execute()
                            st.session_state.last_code=code; st.session_state.last_visitor=visitor.strip()
                            break
                        except Exception as e:
                            if attempt==4: st.error(f"Could not generate code: {e}")
                else: st.warning("Enter visitor name")
            if "last_code" in st.session_state:
                big_code(st.session_state.last_code,f"Generated Code for {st.session_state.get('last_visitor','Visitor')}")
                c1,c2,c3=st.columns([1,2,1])
                with c2: st.image(make_qr(st.session_state.last_code),width=140)
                st.caption("Show this QR/code at the gate")
        with tab2:
            try:
                from streamlit_autorefresh import st_autorefresh; st_autorefresh(interval=5000,key="r")
            except ImportError: pass
            totp=pyotp.TOTP(resident["secret_key"]); big_code(totp.now(),"My Resident Code • Rotating","Changes every 30 seconds • Do not share")
            c1,c2,c3=st.columns([1,2,1])
            with c2: st.image(make_qr(totp.now()),width=140)
            st.caption("For resident identification. Refreshes every 30 seconds.")
        with tab3:
            st.subheader("Change My PIN")
            old_pin=st.text_input("Current PIN",type="password",key="old_pin").strip()
            new_pin=st.text_input(f"New {PIN_LENGTH}-digit PIN",type="password",key="new_pin").strip()
            confirm_pin=st.text_input("Confirm new PIN",type="password",key="confirm_pin").strip()
            if st.button("Change PIN"):
                if old_pin!=resident["pin"]: st.error("❌ Current PIN is wrong")
                elif not (new_pin.isdigit() and len(new_pin)==PIN_LENGTH): st.error(f"❌ New PIN must be exactly {PIN_LENGTH} digits")
                elif new_pin!=confirm_pin: st.error("❌ New PINs do not match")
                elif new_pin==old_pin: st.warning("New PIN is same as old PIN")
                else:
                    supabase.table("residents").update({"pin":new_pin}).eq("id",resident["id"]).execute()
                    st.session_state.resident["pin"]=new_pin; st.success("✅ PIN changed. Use new PIN next login.")
        if st.button("Logout"):
            del st.session_state.resident; st.session_state.pop("last_code",None); st.rerun()
elif role=="Security":
    guards=supabase.table("guards").select("*").eq("is_active",True).execute().data
    guard=st.selectbox("Your name",[g["name"] for g in guards]); pin=st.text_input("Guard PIN",type="password").strip()
    grow=next((g for g in guards if g["name"]==guard),None)
    if grow and pin==grow["pin"]:
        hero("Security • On duty",f"Guard {guard}","Verify Visitor Code")
        code=st.text_input("Enter 6-digit code").strip()
        if st.button("✓ VERIFY"):
            r=supabase.table("visitor_codes").select("*").eq("code",code).order("created_at",desc=True).limit(1).execute()
            v=r.data[0] if r.data else None; now=datetime.now(timezone.utc)
            exp=datetime.fromisoformat(v["expires_at"].replace("Z","+00:00")) if v else None
            if v and v["status"]=="active" and now<exp:
                supabase.table("visitor_codes").update({"status":"used","used_at":now.isoformat()}).eq("id",v["id"]).execute()
                st.markdown(f'<div class="allow"><h2>✓ ALLOW</h2><p>Access Granted</p><h3>{v["visitor_name"]}</h3><p>Visiting Flat {v["flat_no"]} - {v["host_name"]}</p></div>',unsafe_allow_html=True)
                host=supabase.table("residents").select("photo_url,name").eq("id",v["resident_id"]).execute().data
                if host: show_photo(host[0].get("photo_url"),f'Host: {host[0]["name"]}')
                add_log("visitor",v["flat_no"],v["visitor_name"],guard,"ALLOW")
            elif v and v["status"]=="used":
                st.markdown('<div class="deny"><h2>✕ DENY</h2><p>Code already used</p></div>',unsafe_allow_html=True); add_log("visitor",v["flat_no"],v["visitor_name"],guard,"DENY - Used")
            elif v and now>=exp:
                st.markdown('<div class="deny"><h2>✕ DENY</h2><p>Code expired</p></div>',unsafe_allow_html=True); add_log("visitor",v["flat_no"],v["visitor_name"],guard,"DENY - Expired")
            else:
                residents=supabase.table("residents").select("*").eq("is_active",True).execute().data
                found=next((x for x in residents if pyotp.TOTP(x["secret_key"]).verify(code,valid_window=1)),None)
                if found:
                    st.markdown(f'<div class="allow"><h2>✓ ALLOW</h2><p>Resident</p><h3>{found["name"]}</h3><p>Flat {found["flat_no"]}</p><p><b>Check face matches driver</b></p></div>',unsafe_allow_html=True)
                    show_photo(found.get("photo_url"),found["name"]); add_log("resident",found["flat_no"],found["name"],guard,"ALLOW")
                else:
                    st.markdown('<div class="deny"><h2>✕ DENY</h2><p>Invalid or expired code</p></div>',unsafe_allow_html=True); add_log("unknown","-","-",guard,"DENY - Invalid")
    elif pin: st.error(f"❌ Wrong PIN for {guard}. Try again.")
else:
    hero("Admin","Gate Logs","Monitor logs & gate activity")
    password=st.text_input("Admin Password",type="password").strip()
    if password and password==st.secrets.get("ADMIN_PASSWORD",""):
        all_logs=supabase.table("gate_logs").select("result").limit(1000).execute().data
        total=len(all_logs); allowed=sum(1 for x in all_logs if x["result"]=="ALLOW")
        c1,c2,c3=st.columns(3); c1.metric("Total",total); c2.metric("Allowed",allowed); c3.metric("Denied",total-allowed)
        st.subheader("Add New Resident")
        with st.form("add"):
            n=st.text_input("Resident full name"); f=st.text_input("Residence / Flat number"); ph=st.text_input("Phone"); pn=st.text_input("PIN"); photo=st.file_uploader("Resident photo (face)",type=["jpg","jpeg","png"])
            if st.form_submit_button("Add Resident"):
                if n and f and ph and pn:
                    try:
                        res=supabase.table("residents").insert({"name":n.strip(),"flat_no":f.strip(),"phone":ph.strip(),"pin":pn.strip(),"secret_key":pyotp.random_base32(),"is_active":True}).execute()
                        if photo and res.data: upload_photo(res.data[0]["id"],photo)
                        st.success(f"Added {n} - {f}")
                    except Exception as e: st.error(str(e))
                else: st.warning("Fill all fields")
        with st.expander("📷 Upload / change resident photo"):
            people=supabase.table("residents").select("id,name,flat_no,photo_url").order("name").execute().data
            if people:
                labels=[f"{x['name']} - Flat {x['flat_no']}" for x in people]
                choice=st.selectbox("Resident",labels,key="photo_person"); person=people[labels.index(choice)]
                if person.get("photo_url"): st.image(person["photo_url"],width=160)
                new_photo=st.file_uploader("New photo",type=["jpg","jpeg","png"],key="new_photo")
                if st.button("Save Photo") and new_photo:
                    try: upload_photo(person["id"],new_photo); st.success("✅ Photo saved")
                    except Exception as e: st.error(str(e))
        with st.expander("🔑 Reset PIN (forgot PIN)"):
            reset_type=st.selectbox("Reset for",["Resident","Guard"])
            if reset_type=="Resident":
                people=supabase.table("residents").select("id,name,flat_no,phone").order("name").execute().data
                labels=[f"{x['name']} - Flat {x['flat_no']} ({x['phone']})" for x in people]
                table="residents"
            else:
                people=supabase.table("guards").select("id,name").order("name").execute().data
                labels=[x["name"] for x in people]
                table="guards"
            if people:
                choice=st.selectbox("Person",labels); person=people[labels.index(choice)]
                reset_pin=st.text_input(f"New temporary {PIN_LENGTH}-digit PIN",key="reset_pin").strip()
                if st.button("Reset PIN"):
                    if reset_pin.isdigit() and len(reset_pin)==PIN_LENGTH:
                        supabase.table(table).update({"pin":reset_pin}).eq("id",person["id"]).execute()
                        st.success(f"✅ PIN reset for {person['name']} to {reset_pin}. Tell them to change it after login.")
                    else: st.error(f"❌ PIN must be exactly {PIN_LENGTH} digits")
            else: st.info("No people found")
        st.subheader("All Residents")
        residents=supabase.table("residents").select("name,flat_no,phone,is_active").order("flat_no").execute().data
        if residents: st.dataframe(pd.DataFrame(residents),use_container_width=True,height=200,hide_index=True)
        st.subheader("Gate Logs")
        c1,c2=st.columns(2)
        with c1: limit=st.selectbox("Show latest",[20,50,100])
        with c2: search=st.text_input("Search")
        logs=supabase.table("gate_logs").select("checked_at,visitor_name,flat_no,checked_by,result").order("checked_at",desc=True).limit(limit).execute().data
        if logs:
            df=pd.DataFrame(logs)
            if search: df=df[df.astype(str).apply(lambda row: search.lower() in " ".join(row).lower(),axis=1)]
            st.caption(f"Showing {len(df)} latest. Full history in Supabase.")
            st.dataframe(df,use_container_width=True,height=350,hide_index=True)
            st.download_button("Download Logs CSV",df.to_csv(index=False),"gate_logs.csv")
    elif password: st.error("❌ Wrong admin password. Try again.")
