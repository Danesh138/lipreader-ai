import os
import shlex
import subprocess
import tempfile
from pathlib import Path

import gradio as gr

APP_TITLE = "LipReader AI"
MAX_MB = 100
MAX_SECONDS = 16

def analyze_video(video_path):
    if not video_path:
        return "اول یک ویدئو انتخاب کن."

    path = Path(video_path)
    if not path.exists():
        return "فایل ویدئو پیدا نشد."

    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > MAX_MB:
        return f"حجم فایل {size_mb:.1f} مگابایت است؛ سقف فعلی {MAX_MB} مگابایت است."

    # Check duration with ffprobe when available.
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=15
        )
        if probe.returncode == 0 and probe.stdout.strip():
            duration = float(probe.stdout.strip())
            if duration > MAX_SECONDS:
                return f"ویدئو {duration:.1f} ثانیه است. برای این نسخه، ویدئو باید حداکثر {MAX_SECONDS} ثانیه باشد."
    except (FileNotFoundError, ValueError, subprocess.TimeoutExpired):
        pass

    # A real visual speech model is intentionally not faked.
    # Connect a local inference command through LIPREADER_COMMAND.
    command = os.environ.get("LIPREADER_COMMAND", "").strip()
    if not command:
        return (
            "ویدئو دریافت شد، اما هنوز مدل هوش مصنوعی به پروژه وصل نشده است.\n\n"
            "برای فعال‌کردن لب‌خوانی واقعی، باید مدل Visual Speech Recognition "
            "و وزن‌های آموزش‌دیده‌اش نصب شوند. راهنمای اتصال در فایل README_FA.md است.\n\n"
            "نکته: این برنامه صدای ویدئو را برای تشخیص گفتار استفاده نمی‌کند."
        )

    # The configured command must contain {video}; shell is not used.
    if "{video}" not in command:
        return "تنظیم LIPREADER_COMMAND باید شامل جای‌نگهدار {video} باشد."

    args = shlex.split(command.replace("{video}", str(path.resolve())))
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return "پردازش بیش از ۵ دقیقه طول کشید و متوقف شد."
    except Exception as exc:
        return f"اجرای مدل ناموفق بود: {exc}"

    if result.returncode != 0:
        details = (result.stderr or result.stdout or "خطای نامشخص")[-2500:]
        return "مدل اجرا نشد:\n" + details

    return result.stdout.strip() or "مدل اجرا شد، اما متنی برنگرداند."

with gr.Blocks(title=APP_TITLE, theme=gr.themes.Soft()) as demo:
    gr.Markdown(
        """
        # 🧠 LipReader AI
        ### تشخیص گفتار از روی حرکت لب‌ها — بدون استفاده از صدای ویدئو

        یک ویدئوی کوتاه از **یک نفر که رو به دوربین صحبت می‌کند** بارگذاری کن.
        """
    )
    with gr.Row():
        video = gr.Video(label="ویدئوی ورودی", sources=["upload"], format="mp4")
        with gr.Column():
            gr.Markdown(
                """
                **راهنمای ویدئوی مناسب**
                - صورت و دهان واضح و بدون پوشش باشد.
                - ترجیحاً فرد روبه‌روی دوربین باشد.
                - فعلاً ویدئو حداکثر ۱۶ ثانیه باشد.
                - نسخه پایه برای گفتار انگلیسی طراحی شده؛ فارسی نیازمند مدل آموزش‌دیده فارسی است.
                """
            )
            run = gr.Button("🔍 تحلیل حرکت لب‌ها", variant="primary")
    output = gr.Textbox(label="نتیجه تحلیل", lines=9, interactive=False)
    run.click(analyze_video, inputs=video, outputs=output)
    gr.Markdown(
        """
        ---
        **محدودیت مهم:** لب‌خوانی از روی تصویر قطعی نیست؛ شکل ظاهری بعضی صداها و کلمات شبیه هم است.
        خروجی مدل باید به‌عنوان حدس هوش مصنوعی بررسی شود، نه مدرک قطعی درباره حرف‌های یک فرد.
        """
    )

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", "7860")))
