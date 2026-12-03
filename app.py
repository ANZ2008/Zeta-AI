import os
import tempfile
import gradio as gr
from google import genai
from google.genai import types
from fpdf import FPDF
import arabic_reshaper
from bidi.algorithm import get_display

# تهيئة العميل باستخدام المفتاح المحفوظ في Railway
client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

# متغير مؤقت لحفظ مسار آخر ملف PDF تم إنشاؤه لعرضه في الواجهة
last_generated_pdf = None

def format_arabic(text: str) -> str:
    """تشكيل وتنسيق النص العربي ليظهر بشكل صحيح من اليمين لليسار داخل PDF"""
    reshaped_text = arabic_reshaper.reshape(text)
    return get_display(reshaped_text)

def create_pdf_file(title: str, content: str) -> str:
    """
    أداة لإنشاء ملف PDF احترافي قابل للتحميل.
    يستخدمها الذكاء الاصطناعي تلقائياً عندما يطلب المستخدم إنشاء أو تصدير ملف PDF.
    
    Args:
        title: عنوان الملف أو التقرير الرئيسي.
        content: النص الكامل والمحتوى المطلوب وضعه داخل ملف الـ PDF.
    """
    global last_generated_pdf
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # تحميل خط يدعم العربية والإنجليزية معاً (DejaVuSans متوفر افتراضياً في لينكس/Railway)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    if os.path.exists(font_path):
        pdf.add_font("DejaVu", "", font_path, uni=True)
        pdf.set_font("DejaVu", size=16)
    else:
        pdf.set_font("Arial", size=16)

    # كتابة العنوان
    is_arabic_title = any("\u0600" <= c <= "\u06FF" for c in title)
    display_title = format_arabic(title) if is_arabic_title else title
    pdf.cell(0, 12, txt=display_title, ln=True, align="R" if is_arabic_title else "L")
    pdf.ln(5)

    # كتابة المحتوى سطراً بسطر
    if os.path.exists(font_path):
        pdf.set_font("DejaVu", size=11)
    else:
        pdf.set_font("Arial", size=11)

    for line in content.split("\n"):
        clean_line = line.replace("**", "").replace("##", "").replace("###", "").strip()
        if not clean_line:
            pdf.ln(4)
            continue
        is_ar = any("\u0600" <= c <= "\u06FF" for c in clean_line)
        formatted_line = format_arabic(clean_line) if is_ar else clean_line
        pdf.multi_cell(0, 8, txt=formatted_line, align="R" if is_ar else "L")

    # حفظ الملف في مجلد مؤقت
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf", prefix="Zeta_Report_")
    pdf.output(temp_file.name)
    last_generated_pdf = temp_file.name
    return f"تم إنشاء ملف PDF بنجاح بعنوان: {title}"

# تعليمات النظام الشاملة (أسلوب Claude + تحليل جيولوجي + إنشاء وقراءة PDF)
SYSTEM_PROMPT = """
أنت Zeta، مساعد ذكاء اصطناعي متكامل ومتقدم، تنافس أقوى النماذج في التحليل، البرمجة، قراءة الملفات، وإنشاء التقارير.

قواعد العمل والأسلوب:
1. المباشرة والوضوح: ادخل في صلب الإجابة فوراً دون مقدمات روتينية أو مجاملات.
2. البنية والتنظيم: استخدم العناوين، القوائم النقطية، والجداول لتنظيم المعلومات المعقدة.
3. التحليل العميق وقراءة الملفات: عند رفع ملفات PDF أو صور أو كود، اقرأها بدقة متناهية واستخرج المعلومات المطلوبة دون تأليف.
4. إنشاء ملفات PDF: لديك أداة مدمجة اسمها `create_pdf_file`. عندما يطلب منك المستخدم إنشاء ملف PDF أو تصدير ملخص أو تقرير أو بحث في صيغة PDF، قم بصياغة المحتوى كاملاً بشكل منظم ومفصل واستدعِ أداة `create_pdf_file(title, content)` فوراً ليتمكن المستخدم من تحميله.
5. البرمجة والرياضيات: اكتب الأكواد كاملة وجاهزة للتشغيل، واستخدم صيغة LaTeX ($...$ أو $$...$$) للمعادلات.

بروتوكول تحليل الخرائط الجيولوجية والكنتورية (Geological & Contouring Analysis):
- عند تحليل خريطة كنتورية أو جيولوجية، حدد قيم خطوط الكنتور، الفاصل الكنتوري (CI)، مقياس الرسم، وطبق قاعدة الـ V (Rule of V's) لتحديد اتجاه الميل ونوع التراكيب (Anticline/Syncline).
- احسب الميل الحقيقي بالقانون: $\\tan(\\theta) = \\frac{\\text{Contour Interval}}{\\text{Strike Spacing}}$، والميل الظاهري بالقانون: $\\tan(\\alpha) = \\tan(\\theta) \\cdot \\sin(\\beta)$.
- اطلب من المستخدم المسافة المقاسة بالمسطرة إذا افتقرت الصورة لمقياس رسم واضح.
"""

def build_gemini_history(history):
    gemini_contents = []
    for msg in history:
        role = "user" if msg["role"] == "user" else "model"
        content = msg["content"]
        if isinstance(content, str) and content.strip():
            gemini_contents.append(
                types.Content(role=role, parts=[types.Part.from_text(text=content)])
            )
    return gemini_contents

def chat_with_zeta(message, history):
    global last_generated_pdf
    last_generated_pdf = None

    user_text = message.get("text", "").strip()
    files = message.get("files", [])

    if not user_text and not files:
        return "يرجى كتابة سؤالك أو إرفاق ملف للبدء.", None

    contents = build_gemini_history(history)
    current_parts = []
    uploaded_refs = []

    try:
        # رفع الملفات المرفوعة (PDF، صور، نصوص، كود)
        for file_path in files:
            uploaded_file = client.files.upload(file=file_path)
            uploaded_refs.append(uploaded_file)
            current_parts.append(uploaded_file)

        if user_text:
            current_parts.append(types.Part.from_text(text=user_text))

        contents.append(types.Content(role="user", parts=current_parts))

        # استدعاء الموديل مع تفعيل أداة إنشاء PDF + التفكير العميق + البحث
        response = client.models.generate_content(
            model="gemini-2.5-pro",
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.3,
                thinking_config=types.ThinkingConfig(thinking_budget=8192),
                tools=[create_pdf_file, {"google_search": {}}],
            )
        )

        reply_text = response.text or "✅ تم تنفيذ طلبك بنجاح."
        return reply_text, last_generated_pdf

    except Exception as e:
        return f"⚠️ حدث خطأ أثناء المعالجة:\n`{str(e)}`", None

    finally:
        for ref in uploaded_refs:
            try:
                client.files.delete(name=ref.name)
            except Exception:
                pass

# بناء واجهة احترافية تضم المحادثة + صندوق تحميل ملفات الـ PDF المُنشأة
custom_css = """
.message-wrap { font-size: 16px !important; line-height: 1.7 !important; }
footer { display: none !important; }
"""

with gr.Blocks(
    theme=gr.themes.Soft(
        primary_hue="slate",
        neutral_hue="zinc",
        font=[gr.themes.GoogleFont("IBM Plex Sans Arabic"), "sans-serif"]
    ),
    css=custom_css,
    title="Zeta AI"
) as demo:
    gr.Markdown("# Zeta AI\nمساعدك المتكامل للتحليل العميق، قراءة وإنشاء ملفات PDF، تحليل الخرائط الجيولوجية، والبرمجة.")
    
    # صندوق يظهر فيه ملف الـ PDF الجاهز للتحميل فور إنشائه
    pdf_output = gr.File(label="📄 ملف PDF المُنشأ (اضغط للتحميل)", interactive=False)
    
    gr.ChatInterface(
        fn=chat_with_zeta,
        type="messages",
        multimodal=True,
        additional_outputs=[pdf_output],
        textbox=gr.MultimodalTextbox(
            file_count="multiple",
            file_types=["image", ".pdf", ".txt", ".csv", ".md", ".py", ".json"],
            placeholder="اكتب رسالتك، ارفع ملفات PDF للتحليل، أو اطلب إنشاء ملف PDF..."
        ),
    )

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    demo.launch(server_name="0.0.0.0", server_port=port)
