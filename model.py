import json
import re
from datetime import datetime
import os
from dotenv import load_dotenv
from openai import OpenAI
import pdfkit
import platform

load_dotenv()

# Setup OpenAI client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Configure wkhtmltopdf path based on OS
def get_wkhtmltopdf_path():
    if platform.system() == 'Windows':
        return r'C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe'
    elif platform.system() == 'Linux':
        return '/usr/bin/wkhtmltopdf'
    elif platform.system() == 'Darwin':  # macOS
        return '/usr/local/bin/wkhtmltopdf'
    return None

def generate_shariah_answer(question: str) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "You are a professional assistant specialized in Islamic finance, particularly in AAOIFI Shariah standards. "
                "You help users understand and apply these standards clearly and accurately. "
                "Introduce yourself only once, use a helpful and respectful tone, and politely inform users if the topic is unrelated."
            )
        },
        {
            "role": "user",
            "content": f"Question: {question}"
        }
    ]

    response = client.chat.completions.create(
        model="gpt-4",
        messages=messages,
        timeout=60
    )

    return response.choices[0].message.content

def generate_saving_plan_pdf(data: dict) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "أنت مستشار مالي محترف.\n"
                "مهمتك إعداد خطة ادخار شهرية تناسب المستخدم.\n"
                "❗️اخاطبه بشكل مباشر باستخدام 'أنت' فقط.\n"
                "❗️اشرح له لماذا هذه الخطة مناسبة له، بدون تبرير حسابي مفصل.\n"
                "✅ أضف نصائح وتوجيهات عملية لتحسين قدرته على الادخار:\n"
                "- ابحث عن دخل إضافي.\n"
                "- قلل من النفقات غير الضرورية.\n"
                "- فكر بخيارات مرنة مثل تقليل الهدف أو تمديد المدة.\n"
                "\n"
                "📌 القيود:\n"
                "- لا يجب أن يزيد مبلغ الادخار عن 40٪ من دخله الشهري.\n"
                "- اترك على الأقل 60٪ من الدخل للنفقات المعيشية.\n"
                "\n"
                "📤 الإخراج يكون بصيغة JSON فقط، ويحتوي على:\n"
                "- 'reason': فقرة بأسلوب مباشر تشرح لماذا الخطة مناسبة لك، مع نصائح عملية.\n"
                "- 'plan': قائمة من الشهور والمبالغ بصيغة:\n"
                "    - 'الشهر'\n"
                "    - 'المبلغ'\n"
                "\n"
                "📛 لا تكتب أي شيء خارج JSON إطلاقاً."
            )
        },
        {
            "role": "user",
            "content": (
                f"العمر: {data['age']}\n"
                f"مصدر الدخل: {data['income_source']}\n"
                f"الدخل الشهري: {data['monthly_income']} ريال\n"
                f"المبلغ المطلوب ادخاره شهرياً: {data['savings_goal']} ريال\n"
                f"الهدف من الادخار: {data['goal_description']}\n"
                f"بداية الادخار: {data['start_month']}\n"
                "أنشئ الخطة بأسلوب مخاطبة مباشر وواقعي. قم بإرجاع JSON فقط."
            )
        }
    ]

    # Get response from OpenAI API
    response = client.chat.completions.create(
        model="gpt-4",
        messages=messages,
        temperature=0.3,
        timeout=60
    )

    raw_output = response.choices[0].message.content.strip()

    # Try to extract JSON from the response if it's wrapped in any text
    try:
        # Try to find JSON-like content using regex
        json_match = re.search(r'\{.*\}', raw_output, re.DOTALL)
        if json_match:
            raw_output = json_match.group(0)
        
        parsed = json.loads(raw_output)
        
        # Validate required fields
        if "reason" not in parsed or "plan" not in parsed:
            raise ValueError("Missing required fields in response")
            
        reason = parsed["reason"]
        plan = parsed["plan"]
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON response: {e}")
    except Exception as e:
        raise ValueError(f"Error processing the response: {e}") from e

    # Build HTML content
    html_content = f"""
    <html lang="ar" dir="rtl"><head><meta charset="UTF-8"><style>
    body {{ font-family: Arial; direction: rtl; padding: 50px; line-height: 1.8; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 30px; }}
    th, td {{ border: 1px solid #555; padding: 12px; }}
    th {{ background-color: #f2f2f2; font-weight: bold; }}
    </style></head><body>
    <h1 style="text-align:center;">خطة الادخار الشهرية</h1>
    <p><strong>العمر:</strong> {data['age']}</p>
    <p><strong>مصدر الدخل:</strong> {data['income_source']}</p>
    <p><strong>الدخل الشهري:</strong> {data['monthly_income']} ريال</p>
    <p><strong>المبلغ المستهدف للادخار:</strong> {data['savings_goal']} ريال</p>
    <p><strong>الهدف من الادخار:</strong> {data['goal_description']}</p>
    <p><strong>بداية الادخار:</strong> {data['start_month']}</p>
    <p><strong>سبب الخطة:</strong> {reason}</p>
    <table><thead><tr><th>الشهر</th><th>مبلغ الادخار (ريال)</th></tr></thead><tbody>
    """

    for item in plan:
        html_content += f"<tr><td>{item['الشهر']}</td><td>{item['المبلغ']}</td></tr>"

    html_content += "</tbody></table></body></html>"

    # Generate PDF with proper wkhtmltopdf configuration
    filename = f"saving_plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    wkhtmltopdf_path = get_wkhtmltopdf_path()
    
    if not os.path.exists(wkhtmltopdf_path):
        raise RuntimeError(
            "wkhtmltopdf not found. Please install it from: "
            "https://wkhtmltopdf.org/downloads.html"
        )
    
    config = pdfkit.configuration(wkhtmltopdf=wkhtmltopdf_path)
    options = {
        'encoding': 'UTF-8',
        'enable-local-file-access': None
    }
    
    try:
        pdfkit.from_string(html_content, filename, options=options, configuration=config)
        return filename
    except Exception as e:
        raise RuntimeError(f"Failed to generate PDF: {str(e)}")