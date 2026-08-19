import json
import os
import queue
import re
import shutil
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


APP_TITLE = "دستیار برنامه‌نویسی AvalAI و Claude Code"
CONFIG_FILE = Path.home() / ".avalai_claude_gui.json"

DEFAULT_BASE_URL = "https://api.avalai.ir"
DEFAULT_MODEL = "claude-sonnet-5"
DEFAULT_SMALL_MODEL = "claude-haiku-4-5"


class ClaudeGUI:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1000x750")
        self.root.minsize(800, 650)

        self.process = None
        self.log_queue = queue.Queue()

        self.project_var = tk.StringVar()
        self.api_key_var = tk.StringVar()
        self.base_url_var = tk.StringVar(value=DEFAULT_BASE_URL)
        self.model_var = tk.StringVar(value=DEFAULT_MODEL)
        self.small_model_var = tk.StringVar(value=DEFAULT_SMALL_MODEL)
        self.mode_var = tk.StringVar(value="safe")
        self.status_var = tk.StringVar(value="آماده")

        self.create_ui()
        self.load_settings()
        self.process_log_queue()

    def create_ui(self):
        main = ttk.Frame(self.root, padding=15)
        main.pack(fill="both", expand=True)

        title = ttk.Label(
            main,
            text=APP_TITLE,
            font=("Tahoma", 16, "bold")
        )
        title.pack(pady=(0, 15))

        # پروژه
        project_frame = ttk.LabelFrame(
            main,
            text="۱. انتخاب پروژه",
            padding=10
        )
        project_frame.pack(fill="x", pady=5)

        project_entry = ttk.Entry(
            project_frame,
            textvariable=self.project_var
        )
        project_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        ttk.Button(
            project_frame,
            text="انتخاب پوشه",
            command=self.select_project
        ).pack(side="right")

        # تنظیمات اتصال
        connection_frame = ttk.LabelFrame(
            main,
            text="۲. تنظیمات AvalAI",
            padding=10
        )
        connection_frame.pack(fill="x", pady=5)

        ttk.Label(connection_frame, text="کلید API:").grid(
            row=0, column=0, sticky="e", padx=5, pady=5
        )

        ttk.Entry(
            connection_frame,
            textvariable=self.api_key_var,
            show="*"
        ).grid(
            row=0,
            column=1,
            columnspan=3,
            sticky="ew",
            padx=5,
            pady=5
        )

        ttk.Label(connection_frame, text="آدرس API:").grid(
            row=1, column=0, sticky="e", padx=5, pady=5
        )

        ttk.Entry(
            connection_frame,
            textvariable=self.base_url_var
        ).grid(
            row=1,
            column=1,
            columnspan=3,
            sticky="ew",
            padx=5,
            pady=5
        )

        ttk.Label(connection_frame, text="مدل اصلی:").grid(
            row=2, column=0, sticky="e", padx=5, pady=5
        )

        model_combo = ttk.Combobox(
            connection_frame,
            textvariable=self.model_var,
            values=[
                "claude-opus-4-8",
                "claude-sonnet-5",
                "claude-haiku-4-5",
                "gpt-5.5",
                "gemini-3.1-pro-preview",
                "glm-5.2",
                "kimi-k2.7-code"
            ]
        )
        model_combo.grid(
            row=2,
            column=1,
            sticky="ew",
            padx=5,
            pady=5
        )

        ttk.Label(connection_frame, text="مدل سریع:").grid(
            row=2, column=2, sticky="e", padx=5, pady=5
        )

        small_model_combo = ttk.Combobox(
            connection_frame,
            textvariable=self.small_model_var,
            values=[
                "claude-haiku-4-5",
                "claude-sonnet-5",
                "glm-5.2"
            ]
        )
        small_model_combo.grid(
            row=2,
            column=3,
            sticky="ew",
            padx=5,
            pady=5
        )

        connection_frame.columnconfigure(1, weight=1)
        connection_frame.columnconfigure(3, weight=1)

        # سطح دسترسی
        permission_frame = ttk.LabelFrame(
            main,
            text="۳. سطح دسترسی عامل",
            padding=10
        )
        permission_frame.pack(fill="x", pady=5)

        ttk.Radiobutton(
            permission_frame,
            text="حالت ایمن؛ اجازه خواندن و ویرایش فایل‌ها",
            variable=self.mode_var,
            value="safe"
        ).pack(anchor="w", pady=3)

        ttk.Radiobutton(
            permission_frame,
            text="حالت خودکار کامل؛ اجرای فرمان‌ها بدون تأیید",
            variable=self.mode_var,
            value="full"
        ).pack(anchor="w", pady=3)

        warning = ttk.Label(
            permission_frame,
            text=(
                "هشدار: حالت خودکار کامل فقط برای پروژه‌های مطمئن و دارای "
                "نسخه پشتیبان یا Git استفاده شود."
            ),
            foreground="#b00020"
        )
        warning.pack(anchor="w", pady=(5, 0))

        # پرامپت
        prompt_frame = ttk.LabelFrame(
            main,
            text="۴. دستور یا پرامپت",
            padding=10
        )
        prompt_frame.pack(fill="both", expand=False, pady=5)

        self.prompt_text = tk.Text(
            prompt_frame,
            height=8,
            wrap="word",
            font=("Tahoma", 10)
        )
        self.prompt_text.pack(fill="both", expand=True)

        self.prompt_text.insert(
            "1.0",
            "ابتدا ساختار پروژه را بررسی کن. سپس تغییرات زیر را انجام بده:\n\n"
        )

        # دکمه‌ها
        buttons = ttk.Frame(main)
        buttons.pack(fill="x", pady=10)

        ttk.Button(
            buttons,
            text="بررسی محیط",
            command=self.check_environment
        ).pack(side="left", padx=5)

        ttk.Button(
            buttons,
            text="ایجاد CLAUDE.md",
            command=self.create_claude_md
        ).pack(side="left", padx=5)

        self.start_button = ttk.Button(
            buttons,
            text="شروع بررسی و اعمال تغییرات",
            command=self.start_task
        )
        self.start_button.pack(side="left", padx=5)

        self.stop_button = ttk.Button(
            buttons,
            text="توقف",
            command=self.stop_task,
            state="disabled"
        )
        self.stop_button.pack(side="left", padx=5)

        ttk.Label(
            buttons,
            textvariable=self.status_var
        ).pack(side="right", padx=10)

        # گزارش
        log_frame = ttk.LabelFrame(
            main,
            text="گزارش اجرای Claude Code",
            padding=8
        )
        log_frame.pack(fill="both", expand=True, pady=5)

        self.log_text = tk.Text(
            log_frame,
            height=15,
            wrap="word",
            state="disabled",
            background="#111827",
            foreground="#e5e7eb",
            insertbackground="white",
            font=("Consolas", 10)
        )
        self.log_text.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar = ttk.Scrollbar(
            log_frame,
            orient="vertical",
            command=self.log_text.yview
        )
        scrollbar.pack(side="right", fill="y")

        self.log_text.configure(yscrollcommand=scrollbar.set)

    def select_project(self):
        selected = filedialog.askdirectory(
            title="پوشه پروژه را انتخاب کنید",
            initialdir=self.project_var.get() or str(Path.home())
        )

        if selected:
            self.project_var.set(selected)
            self.save_settings()

    def append_log(self, message):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def queue_log(self, message):
        self.log_queue.put(message)

    def process_log_queue(self):
        try:
            while True:
                message = self.log_queue.get_nowait()
                self.append_log(message)
        except queue.Empty:
            pass

        self.root.after(100, self.process_log_queue)

    def resolve_claude_command(self):
        claude_path = shutil.which("claude")

        if not claude_path:
            return None

        # در اغلب سیستم‌ها فایل اجرایی مستقیم قابل استفاده است.
        if os.name != "nt":
            return [claude_path]

        lower_path = claude_path.lower()

        # در ویندوز نصب npm معمولاً claude.cmd ایجاد می‌کند.
        if lower_path.endswith((".cmd", ".bat")):
            node_path = shutil.which("node")
            npm_path = shutil.which("npm.cmd") or shutil.which("npm")

            if node_path and npm_path:
                try:
                    result = subprocess.run(
                        [npm_path, "root", "-g"],
                        capture_output=True,
                        text=True,
                        timeout=15
                    )

                    npm_root = result.stdout.strip()

                    cli_file = (
                        Path(npm_root)
                        / "@anthropic-ai"
                        / "claude-code"
                        / "cli.js"
                    )

                    if cli_file.exists():
                        return [node_path, str(cli_file)]

                except Exception:
                    pass

            comspec = os.environ.get("COMSPEC", "cmd.exe")
            return [comspec, "/d", "/s", "/c", claude_path]

        return [claude_path]

    def check_environment(self):
        self.append_log("\n--- بررسی محیط ---\n")

        python_path = shutil.which("python") or shutil.which("python3")
        node_path = shutil.which("node")
        npm_path = shutil.which("npm")
        claude_command = self.resolve_claude_command()
        git_path = shutil.which("git")

        self.append_log(
            f"Python: {'یافت شد' if python_path else 'یافت نشد'}\n"
        )
        self.append_log(
            f"Node.js: {'یافت شد' if node_path else 'یافت نشد'}\n"
        )
        self.append_log(
            f"NPM: {'یافت شد' if npm_path else 'یافت نشد'}\n"
        )
        self.append_log(
            f"Git: {'یافت شد' if git_path else 'یافت نشد'}\n"
        )
        self.append_log(
            f"Claude Code: {'یافت شد' if claude_command else 'یافت نشد'}\n"
        )

        if claude_command:
            try:
                result = subprocess.run(
                    claude_command + ["--version"],
                    capture_output=True,
                    text=True,
                    timeout=20
                )

                version = result.stdout.strip() or result.stderr.strip()
                self.append_log(f"نسخه Claude Code: {version}\n")

            except Exception as error:
                self.append_log(
                    f"خطا در دریافت نسخه Claude Code: {error}\n"
                )

        if not claude_command:
            self.append_log(
                "\nبرای نصب Claude Code اجرا کنید:\n"
                "npm install -g @anthropic-ai/claude-code\n"
            )

    def validate_inputs(self):
        project = Path(self.project_var.get().strip())

        if not project.exists() or not project.is_dir():
            messagebox.showerror(
                "خطا",
                "لطفاً یک پوشه معتبر برای پروژه انتخاب کنید."
            )
            return False

        prompt = self.prompt_text.get("1.0", "end").strip()

        if not prompt:
            messagebox.showerror(
                "خطا",
                "لطفاً دستور یا پرامپت را وارد کنید."
            )
            return False

        api_key = (
            self.api_key_var.get().strip()
            or os.environ.get("ANTHROPIC_AUTH_TOKEN", "").strip()
            or os.environ.get("ANTHROPIC_API_KEY", "").strip()
        )

        if not api_key:
            messagebox.showerror(
                "خطا",
                "کلید API AvalAI وارد نشده است."
            )
            return False

        model_pattern = r"^[a-zA-Z0-9._:/-]+$"

        if not re.match(model_pattern, self.model_var.get().strip()):
            messagebox.showerror("خطا", "شناسه مدل اصلی معتبر نیست.")
            return False

        if not re.match(
            model_pattern,
            self.small_model_var.get().strip()
        ):
            messagebox.showerror("خطا", "شناسه مدل سریع معتبر نیست.")
            return False

        if not self.resolve_claude_command():
            messagebox.showerror(
                "Claude Code یافت نشد",
                "ابتدا Claude Code را با دستور زیر نصب کنید:\n\n"
                "npm install -g @anthropic-ai/claude-code"
            )
            return False

        return True

    def check_git_status(self, project):
        git_path = shutil.which("git")

        if not git_path:
            self.queue_log(
                "هشدار: Git نصب نیست؛ امکان بازگشت آسان وجود ندارد.\n"
            )
            return

        try:
            inside_repo = subprocess.run(
                [git_path, "rev-parse", "--is-inside-work-tree"],
                cwd=project,
                capture_output=True,
                text=True,
                timeout=10
            )

            if inside_repo.returncode != 0:
                self.queue_log(
                    "هشدار: این پوشه مخزن Git نیست. "
                    "پیشنهاد می‌شود قبل از تغییرات نسخه پشتیبان تهیه کنید.\n"
                )
                return

            status = subprocess.run(
                [git_path, "status", "--porcelain"],
                cwd=project,
                capture_output=True,
                text=True,
                timeout=10
            )

            if status.stdout.strip():
                self.queue_log(
                    "هشدار: پروژه دارای تغییرات ثبت‌نشده در Git است.\n"
                )
            else:
                self.queue_log("وضعیت Git پاک و آماده است.\n")

        except Exception as error:
            self.queue_log(f"بررسی Git انجام نشد: {error}\n")

    def start_task(self):
        if not self.validate_inputs():
            return

        if self.mode_var.get() == "full":
            confirmed = messagebox.askyesno(
                "تأیید حالت خودکار کامل",
                "در این حالت Claude Code می‌تواند فرمان‌های سیستمی را "
                "بدون تأیید اجرا کند.\n\n"
                "آیا از وجود نسخه پشتیبان یا Git مطمئن هستید؟"
            )

            if not confirmed:
                return

        self.save_settings()

        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.status_var.set("در حال اجرا...")

        self.append_log(
            "\n==================================================\n"
            "شروع عملیات جدید\n"
            "==================================================\n"
        )

        worker = threading.Thread(
            target=self.run_claude,
            daemon=True
        )
        worker.start()

    def run_claude(self):
        project = self.project_var.get().strip()
        prompt = self.prompt_text.get("1.0", "end").strip()
        model = self.model_var.get().strip()
        small_model = self.small_model_var.get().strip()

        api_key = (
            self.api_key_var.get().strip()
            or os.environ.get("ANTHROPIC_AUTH_TOKEN", "").strip()
            or os.environ.get("ANTHROPIC_API_KEY", "").strip()
        )

        self.check_git_status(project)

        env = os.environ.copy()
        env["ANTHROPIC_BASE_URL"] = self.base_url_var.get().strip()
        env["ANTHROPIC_AUTH_TOKEN"] = api_key
        env["ANTHROPIC_API_KEY"] = api_key
        env["ANTHROPIC_MODEL"] = model
        env["ANTHROPIC_SMALL_FAST_MODEL"] = small_model
        env["PYTHONIOENCODING"] = "utf-8"

        command = self.resolve_claude_command()

        command += [
            "-p",
            "--model",
            model,
            "--output-format",
            "text"
        ]

        if self.mode_var.get() == "full":
            command.append("--dangerously-skip-permissions")
        else:
            command += [
                "--permission-mode",
                "acceptEdits",
                "--allowedTools",
                "Read",
                "Edit",
                "Write",
                "Glob",
                "Grep"
            ]

        self.queue_log(f"پروژه: {project}\n")
        self.queue_log(f"مدل: {model}\n")
        self.queue_log(
            f"حالت: {'خودکار کامل' if self.mode_var.get() == 'full' else 'ایمن'}\n\n"
        )

        creation_flags = 0

        if os.name == "nt":
            creation_flags = subprocess.CREATE_NO_WINDOW

        try:
            self.process = subprocess.Popen(
                command,
                cwd=project,
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=creation_flags
            )

            # پرامپت از طریق ورودی استاندارد ارسال می‌شود.
            self.process.stdin.write(prompt)
            self.process.stdin.close()

            for line in iter(self.process.stdout.readline, ""):
                if line:
                    self.queue_log(line)

            return_code = self.process.wait()

            if return_code == 0:
                self.queue_log(
                    "\nعملیات با موفقیت به پایان رسید.\n"
                )
            else:
                self.queue_log(
                    f"\nClaude Code با کد {return_code} متوقف شد.\n"
                )

        except Exception as error:
            self.queue_log(f"\nخطای اجرای برنامه: {error}\n")

        finally:
            self.process = None
            self.root.after(0, self.task_finished)

    def stop_task(self):
        if not self.process:
            return

        self.status_var.set("در حال توقف...")
        self.append_log("\nدرخواست توقف ارسال شد...\n")

        try:
            if os.name == "nt":
                subprocess.run(
                    [
                        "taskkill",
                        "/PID",
                        str(self.process.pid),
                        "/T",
                        "/F"
                    ],
                    capture_output=True
                )
            else:
                self.process.terminate()

        except Exception as error:
            self.append_log(f"خطا در توقف: {error}\n")

    def task_finished(self):
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self.status_var.set("آماده")

    def create_claude_md(self):
        project = Path(self.project_var.get().strip())

        if not project.exists():
            messagebox.showerror(
                "خطا",
                "ابتدا پوشه پروژه را انتخاب کنید."
            )
            return

        claude_file = project / "CLAUDE.md"

        if claude_file.exists():
            overwrite = messagebox.askyesno(
                "فایل موجود است",
                "فایل CLAUDE.md از قبل وجود دارد. بازنویسی شود؟"
            )

            if not overwrite:
                return

        content = """# راهنمای Claude Code برای این پروژه

## هدف پروژه
هدف و کاربرد اصلی پروژه را در این قسمت بنویسید.

## قوانین مهم
- قبل از تغییر فایل‌ها، ساختار پروژه را بررسی کن.
- تغییرات غیرضروری انجام نده.
- اطلاعات محرمانه و کلیدهای API را داخل کد ذخیره نکن.
- فایل‌های تنظیمات حساس را در Git ثبت نکن.
- قبل از حذف فایل یا تغییر بزرگ، دلیل آن را توضیح بده.
- سبک فعلی کدنویسی پروژه را حفظ کن.
- پس از تغییرات، خطاهای احتمالی را بررسی کن.

## دستورات پروژه

### نصب وابستگی‌ها
دستور نصب وابستگی‌ها را اینجا بنویسید.

### اجرای پروژه
دستور اجرای پروژه را اینجا بنویسید.

### اجرای آزمون‌ها
دستور اجرای تست‌ها را اینجا بنویسید.

## محدودیت‌ها
محدودیت‌ها و فایل‌هایی که نباید تغییر کنند را اینجا مشخص کنید.
"""

        try:
            claude_file.write_text(content, encoding="utf-8")
            messagebox.showinfo(
                "انجام شد",
                f"فایل زیر ایجاد شد:\n{claude_file}"
            )
        except Exception as error:
            messagebox.showerror(
                "خطا",
                f"ایجاد فایل انجام نشد:\n{error}"
            )

    def save_settings(self):
        # کلید API عمداً ذخیره نمی‌شود.
        settings = {
            "project": self.project_var.get().strip(),
            "base_url": self.base_url_var.get().strip(),
            "model": self.model_var.get().strip(),
            "small_model": self.small_model_var.get().strip(),
            "mode": self.mode_var.get()
        }

        try:
            CONFIG_FILE.write_text(
                json.dumps(
                    settings,
                    ensure_ascii=False,
                    indent=2
                ),
                encoding="utf-8"
            )
        except Exception:
            pass

    def load_settings(self):
        if not CONFIG_FILE.exists():
            return

        try:
            settings = json.loads(
                CONFIG_FILE.read_text(encoding="utf-8")
            )

            self.project_var.set(settings.get("project", ""))
            self.base_url_var.set(
                settings.get("base_url", DEFAULT_BASE_URL)
            )
            self.model_var.set(
                settings.get("model", DEFAULT_MODEL)
            )
            self.small_model_var.set(
                settings.get("small_model", DEFAULT_SMALL_MODEL)
            )
            self.mode_var.set(settings.get("mode", "safe"))

        except Exception:
            pass


def main():
    root = tk.Tk()

    try:
        style = ttk.Style()
        if "vista" in style.theme_names():
            style.theme_use("vista")
        elif "clam" in style.theme_names():
            style.theme_use("clam")
    except Exception:
        pass

    app = ClaudeGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()