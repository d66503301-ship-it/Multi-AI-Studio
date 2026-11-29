import customtkinter as ctk
from curl_cffi import requests
import threading
import json
import os

HISTORY_FILE = "chat_history.json"
SECRETS_FILE = "secrets.json"

# Загружаем ключи из secrets.json (создается автоматически при первом запуске)
DEFAULT_KEYS = {
    "OPENROUTER_API_KEY": "",
    "DEEPSEEK_API_KEY": "",
    "OPENAI_API_KEY": "",
    "ANTHROPIC_API_KEY": "",
    "GEMINI_API_KEY": "",
    "GROK_API_KEY": ""
}

def load_api_keys():
    keys = DEFAULT_KEYS.copy()
    if os.path.exists(SECRETS_FILE):
        try:
            with open(SECRETS_FILE, "r", encoding="utf-8") as f:
                keys.update(json.load(f))
        except Exception:
            pass
    else:
        with open(SECRETS_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_KEYS, f, indent=2)
    return keys

API_KEYS = load_api_keys()

def get_system_prompt(provider, model_name):
    m = (provider + " " + model_name).lower()
    if "deepseek" in m:
        text = (
            "你是深度求索（DeepSeek）开发的智能AI助手。"
            "请准确、清晰、直接地回答用户的问题，并始终使用与用户提问相同的语言进行回复。"
            "严禁自称为 Claude 或 Anthropic 开发的模型。"
        )
    elif "qwen" in m:
        text = "你是通义千问（Qwen），由阿里云开发的智能AI助手。请准确回答问题，并使用用户的语言回复。"
    elif "openai" in m or "gpt" in m or "o3" in m:
        text = "You are ChatGPT, a helpful AI assistant developed by OpenAI. Always respond clearly in the user's language."
    elif "claude" in m or "anthropic" in m:
        text = "You are Claude, a helpful AI assistant created by Anthropic. Always respond thoughtfully in the user's language."
    elif "gemini" in m or "gemma" in m or "google" in m:
        text = "You are a helpful AI assistant developed by Google. Always respond clearly in the user's language."
    elif "grok" in m or "xai" in m:
        text = "You are Grok, an AI assistant developed by xAI. Answer directly and always in the user's language."
    else:
        text = "You are a helpful AI assistant. Always answer clearly and in the user's language."
    return {"role": "system", "content": text}

def get_bot_display_name(provider, model_name):
    m = (provider + " " + model_name).lower()
    if "deepseek" in m: return "DeepSeek"
    if "gpt" in m or "openai" in m: return "ChatGPT"
    if "claude" in m: return "Claude"
    if "gemini" in m: return "Gemini"
    if "gemma" in m: return "Gemma"
    if "grok" in m: return "Grok"
    if "qwen" in m: return "Qwen"
    if "llama" in m: return "Llama"
    return model_name.split("/")[-1]

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class MultiAIChatApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Multi-AI Studio")
        self.geometry("1050x670")
        self.configure(fg_color="#212327")

        self.chats = self.load_saved_chats()
        self.current_chat_name = None
        self.total_tokens = 0
        self.deep_think_enabled = False
        self.openrouter_cache = ["openrouter/free", "google/gemma-4-26b-a4b-it:free"]

        # База официальных провайдеров и их моделей
        DOT = chr(46)
        self.providers = {
            "OpenRouter (Все ИИ)": {
                "key_name": "OPENROUTER_API_KEY",
                "url": f"https://openrouter{DOT}ai/api/v1/chat/completions",
                "models": self.openrouter_cache
            },
            "DeepSeek Official": {
                "key_name": "DEEPSEEK_API_KEY",
                "url": f"https://api{DOT}deepseek{DOT}com/chat/completions",
                "models": ["deepseek-flash", "deepseek-v4-pro"]
            },
            "OpenAI (ChatGPT)": {
                "key_name": "OPENAI_API_KEY",
                "url": f"https://api{DOT}openai{DOT}com/v1/chat/completions",
                "models": ["gpt-4o", "gpt-4o-mini", "o3-mini"]
            },
            "Anthropic (Claude)": {
                "key_name": "ANTHROPIC_API_KEY",
                "url": f"https://api{DOT}anthropic{DOT}com/v1/chat/completions",
                "models": ["claude-3-7-sonnet-latest", "claude-3-5-haiku-latest"]
            },
            "Google (Gemini)": {
                "key_name": "GEMINI_API_KEY",
                "url": f"https://generativelanguage{DOT}googleapis{DOT}com/v1beta/openai/chat/completions",
                "models": ["gemini-2.5-flash", "gemini-2.5-pro"]
            },
            "xAI (Grok)": {
                "key_name": "GROK_API_KEY",
                "url": f"https://api{DOT}x{DOT}ai/v1/chat/completions",
                "models": ["grok-3", "grok-3-mini"]
            }
        }

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ================= 1. ЛЕВАЯ БОКОВАЯ ПАНЕЛЬ =================
        self.sidebar = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color="#17181a")
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        self.logo_label = ctk.CTkLabel(
            self.sidebar, text="🐋 Multi-AI", font=ctk.CTkFont(size=22, weight="bold"), text_color="white"
        )
        self.logo_label.pack(anchor="w", padx=20, pady=(20, 15))

        self.new_chat_btn = ctk.CTkButton(
            self.sidebar, text="+  Новый чат", command=self.create_new_chat,
            fg_color="#2b2d31", hover_color="#383a40", text_color="white",
            corner_radius=20, height=38, font=ctk.CTkFont(size=14)
        )
        self.new_chat_btn.pack(fill="x", padx=15, pady=(0, 15))

        ctk.CTkLabel(
            self.sidebar, text="История чатов", font=ctk.CTkFont(size=12), text_color="#8e9297"
        ).pack(anchor="w", padx=20, pady=(5, 5))

        self.chat_list_frame = ctk.CTkScrollableFrame(self.sidebar, fg_color="transparent")
        self.chat_list_frame.pack(fill="both", expand=True, padx=10, pady=5)

        self.tokens_label = ctk.CTkLabel(
            self.sidebar, text="Токенов за сессию: 0", font=ctk.CTkFont(size=12), text_color="#8e9297"
        )
        self.tokens_label.pack(side="bottom", pady=15)

        # ================= 2. ПРАВАЯ ОСНОВНАЯ ОБЛАСТЬ =================
        self.main_area = ctk.CTkFrame(self, fg_color="#212327", corner_radius=0)
        self.main_area.grid(row=0, column=1, sticky="nsew")
        self.main_area.grid_rowconfigure(1, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        # Верхняя панель с ДВУМЯ выпадающими меню
        top_bar = ctk.CTkFrame(self.main_area, fg_color="transparent", height=50)
        top_bar.grid(row=0, column=0, sticky="ew", padx=20, pady=10)

        self.provider_var = ctk.StringVar(value="OpenRouter (Все ИИ)")
        self.provider_menu = ctk.CTkOptionMenu(
            top_bar, variable=self.provider_var, values=list(self.providers.keys()),
            command=self.on_provider_change,
            fg_color="#2b2d31", button_color="#4d6bfe", button_hover_color="#3b5bdb",
            dropdown_fg_color="#2b2d31", width=210, corner_radius=12
        )
        self.provider_menu.pack(side="left", padx=(0, 10))

        self.model_var = ctk.StringVar(value="Загрузка моделей...")
        self.model_menu = ctk.CTkOptionMenu(
            top_bar, variable=self.model_var, values=["Загрузка моделей..."],
            fg_color="#2b2d31", button_color="#383a40", button_hover_color="#4a4d55",
            dropdown_fg_color="#2b2d31", width=280, corner_radius=12
        )
        self.model_menu.pack(side="left")

        self.del_chat_btn = ctk.CTkButton(
            top_bar, text="Удалить чат", command=self.delete_current_chat,
            fg_color="#3a2528", hover_color="#5c2b32", text_color="#ff8a8a",
            width=100, corner_radius=12
        )
        self.del_chat_btn.pack(side="right")

        self.chat_box = ctk.CTkTextbox(
            self.main_area, fg_color="#212327", text_color="#ececf1",
            font=ctk.CTkFont(size=15), wrap="word", state="disabled"
        )
        self.chat_box.grid(row=1, column=0, sticky="nsew", padx=40, pady=10)

        self.welcome_label = ctk.CTkLabel(
            self.main_area, text="🐋 Чем могу помочь?",
            font=ctk.CTkFont(size=26, weight="bold"), text_color="white"
        )

        input_container = ctk.CTkFrame(self.main_area, fg_color="#2f3136", corner_radius=22)
        input_container.grid(row=2, column=0, sticky="ew", padx=60, pady=(0, 25))
        input_container.grid_columnconfigure(0, weight=1)

        self.entry = ctk.CTkEntry(
            input_container, placeholder_text="Введите сообщение...",
            fg_color="transparent", border_width=0, text_color="white",
            font=ctk.CTkFont(size=15), height=44
        )
        self.entry.grid(row=0, column=0, columnspan=2, sticky="ew", padx=18, pady=(6, 0))
        self.entry.bind("<Return>", lambda e: self.send_message())

        self.think_btn = ctk.CTkButton(
            input_container, text="🧠 Глубокое мышление", command=self.toggle_deep_think,
            fg_color="transparent", border_width=1, border_color="#4a4d55",
            hover_color="#383a40", text_color="#b9bbbe", corner_radius=16, height=30, width=165
        )
        self.think_btn.grid(row=1, column=0, sticky="w", padx=16, pady=(4, 10))

        self.send_btn = ctk.CTkButton(
            input_container, text="↑", width=34, height=34, corner_radius=17,
            fg_color="#4d6bfe", hover_color="#3b5bdb", font=ctk.CTkFont(size=18, weight="bold"),
            command=self.send_message
        )
        self.send_btn.grid(row=1, column=1, sticky="e", padx=14, pady=(4, 10))

        if self.chats:
            self.switch_chat(list(self.chats.keys())[-1])
            self.refresh_sidebar()
        else:
            self.create_new_chat()

        self.on_provider_change("OpenRouter (Все ИИ)")
        threading.Thread(target=self.load_openrouter_models, daemon=True).start()
    def on_provider_change(self, selected_provider):
        models = self.providers[selected_provider]["models"]
        self.model_menu.configure(values=models)
        self.model_var.set(next(iter(models)))

    def load_openrouter_models(self):
        DOT = chr(46)
        try:
            url = f"https://openrouter{DOT}ai/api/v1/models"
            r = requests.get(url, impersonate="chrome", timeout=12)
            if r.status_code == 200:
                free_models = sorted([m["id"] for m in r.json().get("data", []) if m["id"].endswith(":free")])
                if free_models:
                    self.openrouter_cache = ["openrouter/free"] + free_models
                    self.providers["OpenRouter (Все ИИ)"]["models"] = self.openrouter_cache
                    if self.provider_var.get() == "OpenRouter (Все ИИ)":
                        self.after(0, lambda: self.on_provider_change("OpenRouter (Все ИИ)"))
        except Exception:
            pass

    def load_saved_chats(self):
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def save_chats_to_disk(self):
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(self.chats, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def toggle_deep_think(self):
        self.deep_think_enabled = not self.deep_think_enabled
        if self.deep_think_enabled:
            self.think_btn.configure(fg_color="#263859", border_color="#4d6bfe", text_color="#6ea8fe")
        else:
            self.think_btn.configure(fg_color="transparent", border_color="#4a4d55", text_color="#b9bbbe")

    def create_new_chat(self):
        idx = 1
        while f"Новый чат {idx}" in self.chats:
            idx += 1
        chat_id = f"Новый чат {idx}"
        self.chats[chat_id] = []
        self.switch_chat(chat_id)
        self.refresh_sidebar()

    def delete_current_chat(self):
        if self.current_chat_name in self.chats:
            del self.chats[self.current_chat_name]
            self.save_chats_to_disk()
        if self.chats:
            self.switch_chat(list(self.chats.keys())[-1])
            self.refresh_sidebar()
        else:
            self.create_new_chat()

    def switch_chat(self, chat_name):
        self.current_chat_name = chat_name
        history = self.chats[chat_name]

        self.chat_box.configure(state="normal")
        self.chat_box.delete("1.0", "end")

        if not history:
            self.welcome_label.place(relx=0.5, rely=0.42, anchor="center")
        else:
            self.welcome_label.place_forget()
            for msg in history:
                role = "Вы" if msg["role"] == "user" else "ИИ"
                self.chat_box.insert("end", f"{role}:\n{msg['content']}\n\n")

        self.chat_box.configure(state="disabled")

    def refresh_sidebar(self):
        for widget in self.chat_list_frame.winfo_children():
            widget.destroy()

        for name in reversed(list(self.chats.keys())):
            btn = ctk.CTkButton(
                self.chat_list_frame, text=name, anchor="w",
                fg_color="#2b2d31" if name == self.current_chat_name else "transparent",
                hover_color="#2b2d31", text_color="#dcddde", corner_radius=8,
                command=lambda n=name: self.select_chat_from_sidebar(n)
            )
            btn.pack(fill="x", pady=2)

    def select_chat_from_sidebar(self, name):
        self.switch_chat(name)
        self.refresh_sidebar()

    def append_to_chat(self, text):
        self.welcome_label.place_forget()
        self.chat_box.configure(state="normal")
        self.chat_box.insert("end", text)
        self.chat_box.see("end")
        self.chat_box.configure(state="disabled")

    def send_message(self):
        prompt = self.entry.get().strip()
        if not prompt:
            return

        provider = self.provider_var.get()
        model = self.model_var.get()

        self.entry.delete(0, "end")
        history = self.chats[self.current_chat_name]

        if len(history) == 0 and self.current_chat_name.startswith("Новый чат"):
            new_title = prompt[:24] + ("..." if len(prompt) > 24 else "")
            if new_title not in self.chats:
                self.chats[new_title] = self.chats.pop(self.current_chat_name)
                self.current_chat_name = new_title
                self.refresh_sidebar()

        history.append({"role": "user", "content": prompt})
        self.append_to_chat(f"Вы:\n{prompt}\n\n")
        self.send_btn.configure(state="disabled", text="...")

        threading.Thread(
            target=self.fetch_reply,
            args=(self.current_chat_name, provider, model),
            daemon=True
        ).start()

    def fetch_reply(self, chat_name, provider, model):
        prov_info = self.providers[provider]
        api_key = API_KEYS.get(prov_info["key_name"], "").strip()
        url = prov_info["url"]

        # Твоя пасхалка, если ключ от выбранного провайдера не подключен
        if not api_key or len(api_key) < 10:
            self.chats[chat_name].pop()
            self.after(0, lambda: self.append_to_chat(
                "[Ошибка]: что ты подумал бесплатно без апи будешь сидеть подключи апи нормальный\n\n"
            ))
            self.after(0, lambda: self.send_btn.configure(state="normal", text="↑"))
            return

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        sys_prompt = get_system_prompt(provider, model)
        data = {
            "model": model,
            "messages": [sys_prompt] + self.chats[chat_name]
        }

        try:
            r = requests.post(url, headers=headers, json=data, impersonate="chrome", timeout=60)
            if not r.text.strip():
                raise ValueError(f"Пустой ответ от сервера (HTTP {r.status_code})")
            try:
                res = r.json()
            except Exception:
                raise ValueError(f"HTTP {r.status_code}: {r.text[:250]}")

            choices = res.get("choices")
            if choices and isinstance(choices, list):
                msg = next(iter(choices)).get("message", {})
                answer = msg.get("content") or ""
                reasoning = msg.get("reasoning") or msg.get("reasoning_content")
                usage = res.get("usage", {}).get("total_tokens", 0)

                self.chats[chat_name].append({"role": "assistant", "content": answer})
                self.save_chats_to_disk()
                self.total_tokens += usage

                bot_name = get_bot_display_name(provider, model)

                def update_ui():
                    if self.current_chat_name == chat_name:
                        if reasoning:
                            self.append_to_chat(f"[Глубокое мышление]:\n{reasoning}\n\n")
                        self.append_to_chat(f"{bot_name} ({model.split('/')[-1]}):\n{answer}\n\n")
                    self.tokens_label.configure(text=f"Токенов за сессию: {self.total_tokens}")

                self.after(0, update_ui)
            else:
                self.chats[chat_name].pop()
                err_msg = json.dumps(res, ensure_ascii=False)
                if r.status_code in (401, 402) or "Insufficient Balance" in err_msg or "invalid_api_key" in err_msg:
                    self.after(0, lambda: self.append_to_chat(
                        "[Ошибка]: что ты подумал бесплатно без апи будешь сидеть подключи апи нормальный\n\n"
                    ))
                else:
                    self.after(0, lambda m=err_msg: self.append_to_chat(f"[Ошибка API]: {m}\n\n"))
        except Exception as e:
            self.chats[chat_name].pop()
            err_str = str(e)
            self.after(0, lambda m=err_str: self.append_to_chat(f"[Ошибка]: {m}\n\n"))
        finally:
            self.after(0, lambda: self.send_btn.configure(state="normal", text="↑"))

if __name__ == "__main__":
    app = MultiAIChatApp()
    app.mainloop()
