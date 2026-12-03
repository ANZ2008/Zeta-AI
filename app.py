import os
import gradio as gr
from google import genai
from google.genai import types
from PIL import Image

api_key = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)

def chat_with_ai(message, history):
    text = message.get("text", "")
    files = message.get("files", [])
    
    contents = []
    if files:
        for file_path in files:
            img = Image.open(file_path)
            contents.append(img)
            
    if text:
        contents.append(text)
        
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction="أنت مساعد ذكاء اصطناعي اسمك Zeta. أجب بوضوح ومساعدة وبأسلوب ودود."
        )
    )
    return response.text

demo = gr.ChatInterface(
    fn=chat_with_ai,
    multimodal=True,
    title="Zeta",
    description="أهلاً بك في Zeta! اكتب سؤالك أو ارفع صورة للبدء."
)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    demo.launch(server_name="0.0.0.0", server_port=port)
