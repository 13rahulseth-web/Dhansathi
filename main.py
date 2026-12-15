import os
import re
import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv

load_dotenv()


def _clean_env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip().strip('"').strip("'")


PUBLIC_SERVER_URL = _clean_env("PUBLIC_SERVER_URL", "http://localhost:8000")
WATSONX_API_KEY = _clean_env("WATSONX_API_KEY", "")
ORCHESTRATE_AGENT_URL = _clean_env("ORCHESTRATE_AGENT_URL", "")
USE_LIVE_WXO = _clean_env("USE_LIVE_WXO", "false").lower() == "true"
AUTH_MODE = _clean_env("AUTH_MODE", "direct").lower()  # "direct" or "iam"
FALLBACK_ON_ERROR = _clean_env("FALLBACK_ON_ERROR", "true").lower() == "true"

app = FastAPI(
    title="Dhansathi Guide - Digital Financial Literacy API",
    description="Custom personalization skills and agent gateway for IBM watsonx Orchestrate.",
    version="1.0.0",
    servers=[{"url": PUBLIC_SERVER_URL}],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LoanEvaluationRequest(BaseModel):
    loan_type: str = Field(..., description="Type of loan: home, education, auto, personal, or microfinance")
    offered_interest_rate: float = Field(..., description="Annual interest rate (%) offered by the lender")
    monthly_income: float = Field(..., description="User's net monthly take-home income in INR")
    proposed_emi: float = Field(..., description="Monthly EMI amount in INR")


class BudgetPlanRequest(BaseModel):
    monthly_income: float = Field(..., description="Net monthly take-home income in INR")
    location_tier: str = Field(..., description="City type: metro, semi-urban, or rural")
    existing_emi: float = Field(default=0.0, description="Existing monthly loan EMIs in INR")


class ScamCheckRequest(BaseModel):
    scenario_description: str = Field(..., description="Message, QR request, link, or call received by the user")


class ChatRequest(BaseModel):
    message: str
    language: str = "English"


@app.get("/health")
def health_check():
    live_configured = bool(USE_LIVE_WXO and WATSONX_API_KEY and ORCHESTRATE_AGENT_URL)
    return {
        "status": "ok",
        "use_live_wxo": USE_LIVE_WXO,
        "auth_mode": AUTH_MODE,
        "fallback_on_error": FALLBACK_ON_ERROR,
        "watsonx_key_loaded": bool(WATSONX_API_KEY),
        "orchestrate_url_configured": bool(ORCHESTRATE_AGENT_URL),
        "mode": "live_watsonx" if live_configured else "local_rag_fallback",
    }


@app.post(
    "/evaluate-loan",
    operation_id="evaluate_loan_safety",
    summary="Evaluate if a loan interest rate and EMI are safe for the user's income",
)
def evaluate_loan_safety(data: LoanEvaluationRequest):
    benchmarks = {
        "home": (8.0, 10.5),
        "education": (8.5, 11.5),
        "auto": (9.0, 14.0),
        "personal": (10.5, 18.0),
        "microfinance": (18.0, 24.0),
    }
    low, high = benchmarks.get(data.loan_type.lower().strip(), (10.0, 18.0))
    emi_ratio = (data.proposed_emi / data.monthly_income) * 100 if data.monthly_income > 0 else 100.0

    if data.offered_interest_rate <= high:
        rate_verdict = "Safe / Within Regulated Market Range"
    elif data.offered_interest_rate <= 24.0:
        rate_verdict = "Moderately High — Compare regulated bank offers first"
    else:
        rate_verdict = "High Risk / Predatory Alert (Exceeds 24% APR)"

    emi_verdict = (
        "Affordable (Within 35%–40% safe income limit)"
        if emi_ratio <= 40.0
        else "High Financial Stress (Exceeds 40% safe EMI-to-income limit)"
    )

    return {
        "loan_type": data.loan_type,
        "safe_market_range_percent": f"{low}% - {high}% p.a.",
        "offered_rate_percent": data.offered_interest_rate,
        "rate_assessment": rate_verdict,
        "emi_to_income_percent": round(emi_ratio, 1),
        "emi_assessment": emi_verdict,
        "rbi_tip": "Always check the Key Fact Statement (KFS) and Annual Percentage Rate (APR) before signing.",
    }


@app.post(
    "/personal-budget",
    operation_id="generate_personal_budget",
    summary="Generate a localized 50-30-20 monthly budget and emergency fund target",
)
def generate_personal_budget(data: BudgetPlanRequest):
    is_metro = data.location_tier.lower().strip() == "metro"
    needs_pct = 0.55 if is_metro else 0.50
    wants_pct = 0.25 if is_metro else 0.30
    savings_pct = 0.20

    needs_amt = round(data.monthly_income * needs_pct, 2)
    wants_amt = round(data.monthly_income * wants_pct, 2)
    savings_amt = round(data.monthly_income * savings_pct, 2)

    return {
        "location_tier": data.location_tier,
        "allocation_split": f"{int(needs_pct*100)}% Needs / {int(wants_pct*100)}% Wants / {int(savings_pct*100)}% Savings",
        "monthly_needs_inr": needs_amt,
        "monthly_wants_inr": wants_amt,
        "monthly_savings_inr": savings_amt,
        "recommended_emergency_fund_inr": round(needs_amt * 3, 2),
        "tip": "Pay yourself first by transferring savings into a separate account on payday.",
    }


@app.post(
    "/check-scam",
    operation_id="analyze_scam_risk",
    summary="Analyze a suspicious SMS, QR code, or loan offer for financial fraud indicators",
)
def analyze_scam_risk(data: ScamCheckRequest):
    text = data.scenario_description.lower()
    red_flags = []

    if any(k in text for k in ["qr", "pin", "receive", "refund", "cashback", "prize", "lottery"]):
        red_flags.append("UPI PIN / QR Receive Trap: A UPI PIN is ONLY needed to send money, never to receive money or refunds.")
    if any(k in text for k in ["kyc", "link", "http", "block", "suspend", "pan", "aadhaar"]):
        red_flags.append("Phishing / Fake KYC Link: Banks never send clickable SMS/WhatsApp links for KYC updates.")
    if any(k in text for k in ["anydesk", "teamviewer", "quicksupport", "screen"]):
        red_flags.append("Remote Access Scam: Never install screen-sharing apps for bank or payment support.")
    if any(k in text for k in ["apk", "instant loan", "contacts", "upfront fee"]):
        red_flags.append("Unregulated Digital Lending App: Verify lender registration on the RBI website and never pay upfront fees.")

    has_strong_red_flag = len(red_flags) > 0
    if not red_flags:
        red_flags.append("Verify the sender on your bank's official website and never share OTP, PIN, or CVV.")

    return {
        "risk_level": "HIGH RISK — LIKELY FRAUD" if has_strong_red_flag else "MODERATE — VERIFY SENDER",
        "detected_red_flags": red_flags,
        "emergency_action": "Call 1930 (National Cyber Crime Helpline) immediately and report at cybercrime.gov.in.",
    }


async def get_ibm_iam_token(api_key: str) -> str:
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            "https://iam.cloud.ibm.com/identity/token",
            data={
                "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
                "apikey": api_key,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        resp.raise_for_status()
        return resp.json()["access_token"]


def extract_agent_reply(payload: dict) -> str:
    if isinstance(payload.get("output"), dict) and payload["output"].get("text"):
        return str(payload["output"]["text"])
    if isinstance(payload.get("result"), dict) and payload["result"].get("text"):
        return str(payload["result"]["text"])
    if isinstance(payload.get("messages"), list) and payload["messages"]:
        last_msg = payload["messages"][-1]
        if isinstance(last_msg, dict) and last_msg.get("content"):
            return str(last_msg["content"])
    if payload.get("reply") or payload.get("text"):
        return str(payload.get("reply") or payload.get("text"))
    return str(payload)


def build_local_fallback_reply(req: ChatRequest) -> str:
    lang = req.language.strip().lower()
    msg = req.message.lower()
    numbers = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", req.message)]

    is_scam = any(k in msg for k in ["upi", "qr", "scam", "pin", "kyc", "otp", "fraud", "whatsapp", "link", "1930", "taka", "scan"])
    is_loan = any(k in msg for k in ["loan", "interest", "emi", "borrow", "apr", "%"])
    is_budget = any(k in msg for k in ["budget", "save", "saving", "salary", "expense", "50-30-20", "50/30/20"])

    income = next((n for n in numbers if n >= 1000), None)
    rate = next((n for n in numbers if 1 <= n <= 60), None)

    if "bengali" in lang or "bangla" in lang:
        if is_scam:
            return (
                "সতর্কতা (RBI ও NPCI নির্দেশিকা): টাকা গ্রহণ, রিফান্ড বা পুরস্কার পাওয়ার জন্য কখনো QR কোড স্ক্যান করবেন না, "
                "অজানা KYC লিংকে ক্লিক করবেন না বা UPI PIN/OTP দেবেন না। UPI PIN শুধুমাত্র টাকা পাঠানোর/কাটার জন্য ব্যবহৃত হয়। "
                "প্রতারণার শিকার হলে অবিলম্বে 1930 হেল্পলাইনে কল করুন এবং cybercrime.gov.in-এ অভিযোগ জানান।"
            )
        if is_loan:
            rate_part = f" প্রস্তাবিত {rate}% সুদের হার সাধারণ নিয়ন্ত্রিত পার্সোনাল লোনের (১০.৫%–১৮% বার্ষিক) তুলনায় বেশি—Key Fact Statement (KFS) ও APR যাচাই করুন।" if rate else " নিয়ন্ত্রিত পার্সোনাল লোনের সুদ সাধারণত ১০.৫%–১৮% বার্ষিক হয়ে থাকে।"
            emi_part = f" মাসিক ₹{income:,.0f} আয়ে মোট EMI মাসিক ₹{income * 0.40:,.0f}-এর মধ্যে (৩৫%–৪০% নিরাপদ সীমা) রাখুন।" if income else " মোট মাসিক EMI আয়ের ৩৫%–৪০%-এর মধ্যে রাখুন।"
            return f"লোন ও EMI যাচাই:{rate_part}{emi_part}"
        if is_budget:
            if income:
                return (
                    f"₹{income:,.0f}/মাস আয়ের জন্য ৫০-৩০-২০ বাজেট: "
                    f"প্রয়োজন (Needs): ₹{income*0.50:,.0f} (৫০%) | শখ/ইচ্ছা (Wants): ₹{income*0.30:,.0f} (৩০%) | সঞ্চয় ও ইমার্জেন্সি ফান্ড: ₹{income*0.20:,.0f} (২০%)। "
                    f"আলাদা অ্যাকাউন্টে ৩–৬ মাসের জরুরি তহবিল (₹{income*0.50*3:,.0f}–₹{income*0.50*6:,.0f}) রাখুন।"
                )
            return "৫০-৩০-২০ বাজেট নিয়ম: ৫০% প্রয়োজনীয় খরচ, ৩০% ইচ্ছা/লাইফস্টাইল, এবং ২০% সঞ্চয় ও ইমার্জেন্সি ফান্ডে (মেট্রো শহরে ৫৫-২৫-২০) রাখুন।"
        return (
            "নমস্কার! আমি ধনসাথী গাইড (Dhansathi Guide)। নিরাপদ UPI ব্যবহার, QR/KYC প্রতারণা থেকে সুরক্ষা (হেল্পলাইন 1930), "
            "ন্যায্য লোনের সুদের হার ও EMI যাচাই, এবং মাসিক বাজেট পরিকল্পনায় আমি সাহায্য করতে পারি।"
        )

    if "hindi" in lang:
        if is_scam:
            return (
                "सुरक्षा चेतावनी (RBI व NPCI नियम): पैसे पाने, रिफंड या इनाम के लिए कभी QR कोड स्कैन न करें, "
                "अज्ञात KYC लिंक पर क्लिक न करें या UPI PIN/OTP साझा न करें। UPI PIN केवल पैसे भेजने/कटने के लिए होता है। "
                "धोखाधड़ी होने पर तुरंत 1930 पर कॉल करें और cybercrime.gov.in पर शिकायत दर्ज करें।"
            )
        if is_loan:
            rate_part = f" {rate}% ब्याज दर सामान्य पर्सनल लोन (10.5%–18.0% वार्षिक) से अधिक है—कृपया Key Fact Statement (KFS) और APR जांचें।" if rate else " विनियमित पर्सनल लोन की ब्याज दर आमतौर पर 10.5%–18.0% वार्षिक होती है।"
            emi_part = f" ₹{income:,.0f} मासिक आय पर कुल EMI ₹{income * 0.40:,.0f}/माह (35%–40% सुरक्षित सीमा) से कम रखें।" if income else " कुल मासिक EMI अपनी शुद्ध मासिक आय के 35%–40% के भीतर रखें।"
            return f"लोन व EMI जांच:{rate_part}{emi_part}"
        if is_budget:
            if income:
                return (
                    f"₹{income:,.0f}/माह के लिए 50-30-20 बजट: "
                    f"ज़रूरतें (Needs): ₹{income*0.50:,.0f} (50%) | इच्छाएं (Wants): ₹{income*0.30:,.0f} (30%) | बचत व इमरजेंसी फंड: ₹{income*0.20:,.0f} (20%)। "
                    f"अलग खाते में 3–6 महीने का इमरजेंसी फंड (₹{income*0.50*3:,.0f}–₹{income*0.50*6:,.0f}) बनाएं।"
                )
            return "50-30-20 बजट नियम: 50% ज़रूरतों पर, 30% इच्छाओं पर, और 20% बचत व इमरजेंसी फंड (मेट्रो शहरों में 55-25-20) में रखें।"
        return (
            "नमस्ते! मैं धनसाथी गाइड हूँ। सुरक्षित UPI भुगतान, QR/KYC स्कैम से बचाव (हेल्पलाइन 1930), "
            "लोन ब्याज दर व EMI जांच, और मासिक बजट बनाने में मैं आपकी मदद कर सकता हूँ।"
        )

    if "hinglish" in lang:
        if is_scam:
            return (
                "Safety Alert (RBI & NPCI Rules): Paise receive karne, refund ya prize ke liye kabhi QR code scan mat karo, "
                "unknown KYC link par click mat karo, aur UPI PIN/OTP kisi ko mat batao. UPI PIN sirf paise bhejne/debit karne ke liye hota hai. "
                "Fraud ho jaye to turant 1930 par call karo aur cybercrime.gov.in par report karo."
            )
        if is_loan:
            rate_part = f" {rate}% interest rate normal personal loan range (10.5%–18.0% p.a.) se zyada hai—Key Fact Statement (KFS) aur APR zaroor check karo." if rate else " Regulated personal loans usually 10.5%–18.0% p.a. ke aas-paas hote hain."
            emi_part = f" ₹{income:,.0f}/month income par total EMI ₹{income * 0.40:,.0f}/month (35%–40% safe limit) ke andar rakho." if income else " Total monthly EMI apni net monthly income ke 35%–40% ke andar rakho."
            return f"Loan & EMI Check:{rate_part}{emi_part}"
        if is_budget:
            if income:
                return (
                    f"₹{income:,.0f}/month ke liye 50-30-20 Budget: "
                    f"Needs: ₹{income*0.50:,.0f} (50%) | Wants: ₹{income*0.30:,.0f} (30%) | Savings & Emergency Fund: ₹{income*0.20:,.0f} (20%). "
                    f"Ek alag account mein 3–6 months ka emergency fund (₹{income*0.50*3:,.0f}–₹{income*0.50*6:,.0f}) banao."
                )
            return "50-30-20 Budget Rule: 50% Needs, 30% Wants, aur 20% Savings/Emergency Fund (Metro cities mein 55-25-20) mein allocate karo."
        return (
            "Namaste! Main Dhansathi Guide hoon. Safe UPI payments, QR/KYC scam se bachav (1930 helpline), "
            "loan interest rate & EMI check, aur monthly budget banane mein main madad kar sakta hoon."
        )

    # Default English
    if is_scam:
        return (
            "Safety Alert (RBI & NPCI Guidelines): Never scan a QR code, click unknown KYC links, or enter your UPI PIN/OTP to receive money, refunds, or prizes. "
            "A UPI PIN is used ONLY to send/deduct money. If fraud occurs, call 1930 immediately and report at cybercrime.gov.in."
        )
    if is_loan:
        rate_part = f" An offered rate of {rate}% is above typical regulated personal loan ranges (10.5%–18.0% p.a.)—check the Key Fact Statement (KFS) and APR." if rate and rate > 18 else " Regulated personal loans typically range from 10.5%–18.0% p.a."
        emi_part = f" On a ₹{income:,.0f}/month income, aim to keep total EMIs under ₹{income * 0.40:,.0f}/month (35%–40% safe limit)." if income else " Keep total monthly EMIs within 35%–40% of net monthly income."
        return f"Loan & EMI Check:{rate_part}{emi_part}"
    if is_budget:
        if income:
            return (
                f"50-30-20 Budget for ₹{income:,.0f}/mo: "
                f"Needs: ₹{income*0.50:,.0f} (50%) | Wants: ₹{income*0.30:,.0f} (30%) | Savings & Emergency Fund: ₹{income*0.20:,.0f} (20%). "
                f"Target a 3–6 month emergency fund (₹{income*0.50*3:,.0f}–₹{income*0.50*6:,.0f}) in a separate account."
            )
        return (
            "50-30-20 Budgeting Guide: Allocate ~50% to Needs, ~30% to Wants, and ~20% to Savings/Emergency Fund (or 55% Needs / 25% Wants / 20% Savings in Metro cities). "
            "Save first on payday and build a 3–6 month emergency reserve."
        )
    return (
        f'Regarding "{req.message.strip()}": I can help with UPI & QR payment safety, spotting KYC/phishing scams (1930 helpline), '
        "evaluating loan interest rates & EMI limits, or building a 50-30-20 monthly budget. Share your numbers or scenario for tailored guidance."
    )


@app.post("/chat")
async def chat_with_agent(req: ChatRequest):
    if USE_LIVE_WXO and WATSONX_API_KEY and ORCHESTRATE_AGENT_URL:
        try:
            bearer_token = (
                await get_ibm_iam_token(WATSONX_API_KEY)
                if AUTH_MODE == "iam"
                else WATSONX_API_KEY
            )
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    ORCHESTRATE_AGENT_URL,
                    headers={
                        "Authorization": f"Bearer {bearer_token}",
                        "Content-Type": "application/json",
                    },
                    json={"input": {"text": f"[Preferred Language: {req.language}] {req.message}"}},
                )
                response.raise_for_status()
                data = response.json()
                return {
                    "reply": extract_agent_reply(data),
                    "source": "IBM watsonx Orchestrate Live Agent",
                }
        except Exception as e:
            if FALLBACK_ON_ERROR:
                return {
                    "reply": build_local_fallback_reply(req),
                    "source": f"Dhansathi Local RAG Fallback (Live API note: {type(e).__name__})",
                }
            return {
                "reply": f"Agent connection error: {str(e)}",
                "source": "Error",
            }

    return {
        "reply": build_local_fallback_reply(req),
        "source": "Dhansathi RAG Knowledge Base",
    }