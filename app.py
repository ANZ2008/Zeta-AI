import os
import tempfile
import gradio as gr
from google import genai
from fpdf import FPDF
import arabic_reshaper
from bidi.algorithm import get_display

# إعداد عميل Gemini API تلقائياً من متغيرات البيئة (GEMINI_API_KEY أو API_KEY)
api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("API_KEY")
client = genai.Client(api_key=api_key) if api_key else None


def format_arabic_text(text: str) -> str:
    """تشكيل وربط الحروف العربية وضبط اتجاه النص للـ PDF"""
    reshaped = arabic_reshaper.reshape(text)
    return get_display(reshaped)


def generate_pdf(content: str) -> str:
    """تحويل النص الناتج إلى ملف PDF يدعم العربية"""
    pdf = FPDF()
    pdf.add_page()

    # البحث عن خط يدعم العربية في بيئة لينكس (Railway / Koyeb)
    font_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    selected_font = next((p for p in font_paths if os.path.exists(p)), None)

    if selected_font:
        pdf.add_font("ArabicFont", "", selected_font, uni=True)
        pdf.set_font("ArabicFont", size=12)
        for line in content.split("\n"):
            if line.strip():
                formatted_line = format_arabic_text(line)
                pdf.multi_cell(0, 8, txt=formatted_line, align="R")
            else:
                pdf.ln(4)
    else:
        # خط احتياطي في حال عدم توفر خطوط يونيكود على السيرفر
        pdf.set_font("Arial", size=12)
        pdf.multi_cell(0, 8, txt=content.encode("latin-1", "replace").decode("latin-1"))

    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    pdf.output(temp_file.name)
    return temp_file.name


def process_request(user_prompt: str, system_instruction: str, export_pdf: bool):
    if not client:
        return "⚠️ خطأ: لم يتم العثور على مفتاح API. أضف GEMINI_API_KEY في إعدادات السيرفر.", None

    if not user_prompt.strip():
        return "الرجاء كتابة سؤالك أو طلبك أولاً.", None

    try:
        config = {}
        if system_instruction and system_instruction.strip():
            config["system_instruction"] = system_instruction.strip()

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=user_prompt,
            config=config if config else None,
        )

        reply_text = response.text or "لم يتم إرجاع أي نص."
        pdf_path = generate_pdf(reply_text) if export_pdf else None

        return reply_text, pdf_path

    except Exception as e:
        return f"❌ حدث خطأ أثناء المعالجة:\n{str(e)}", None


# بناء واجهة Gradio
with gr.Blocks(title="Zeta-AI", theme=gr.themes.Soft()) as demo:
    gr.Markdown("# 🤖 Zeta-AI Assistant")
    gr.Markdown("مساعدك الذكي المدعوم بـ Gemini مع إمكانية تصدير الردود كملف PDF.")

    with gr.Row():
        with gr.Column(scale=2):
            prompt_input = gr.Textbox(
                label="اكتب رسالتك أو سؤالك هنا",
                placeholder="اكتب طلبك بالتفصيل...",
                lines=5,
            )
            with gr.Accordion("إعدادات متقدمة (System Prompt)", open=False):
                sys_input = gr.Textbox(
                    label="توجيهات النظام (اختياري)",
                    placeholder="مثال: أجب بأسلوب أكاديمي مختصر باللغة العربية...",
                    lines=2,
                )
            pdf_checkbox = gr.Checkbox(label="تصدير النتيجة كملف PDF", value=False)
            submit_btn = gr.Button("إرسال ✨", variant="primary")

        with gr.Column(scale=3):
            output_text = gr.Textbox(label="الرد", lines=12, interactive=False)
            output_pdf = gr.File(label="تحميل ملف الـ PDF")

    submit_btn.click(
        fn=process_request,
        inputs=[prompt_input, sys_input, pdf_checkbox],
        outputs=[output_text, output_pdf],
    )

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    demo.launch(
        server_name="0.0.0.0",
        server_port=port,
        ssr_mode=False,
    )
