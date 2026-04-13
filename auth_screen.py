import customtkinter as ctk
from database import create_user, verify_code, login, login_guest

class AuthScreen(ctk.CTkFrame):
    def __init__(self, master, on_success_callback):
        super().__init__(master)
        self.on_success = on_success_callback
        
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # Frames for the different steps
        self.login_frame = self.create_login_frame()
        self.signup_frame = self.create_signup_frame()
        self.verify_frame = self.create_verify_frame()
        
        self.show_login()
        
    def show_login(self):
        self.signup_frame.grid_remove()
        self.verify_frame.grid_remove()
        self.login_frame.grid(row=0, column=0, sticky="nsew", padx=40, pady=40)
        
    def show_signup(self):
        self.login_frame.grid_remove()
        self.verify_frame.grid_remove()
        self.signup_frame.grid(row=0, column=0, sticky="nsew", padx=40, pady=40)
        
    def show_verify(self, email):
        self.current_verify_email = email
        self.login_frame.grid_remove()
        self.signup_frame.grid_remove()
        self.verify_frame.grid(row=0, column=0, sticky="nsew", padx=40, pady=40)

    def create_login_frame(self):
        frame = ctk.CTkFrame(self)
        frame.grid_columnconfigure(0, weight=1)
        
        title = ctk.CTkLabel(frame, text="Login to RSVP Reader", font=ctk.CTkFont(size=24, weight="bold"))
        title.grid(row=0, column=0, pady=(30, 20))
        
        self.login_email = ctk.CTkEntry(frame, placeholder_text="Email", width=250)
        self.login_email.grid(row=1, column=0, pady=10)
        
        self.login_password = ctk.CTkEntry(frame, placeholder_text="Password", show="*", width=250)
        self.login_password.grid(row=2, column=0, pady=10)
        
        self.login_error = ctk.CTkLabel(frame, text="", text_color="red")
        self.login_error.grid(row=3, column=0)
        
        login_btn = ctk.CTkButton(frame, text="Login", command=self.handle_login, width=250)
        login_btn.grid(row=4, column=0, pady=(10, 5))
        
        switch_signup_btn = ctk.CTkButton(frame, text="Create Account", fg_color="transparent", 
                                          command=self.show_signup)
        switch_signup_btn.grid(row=5, column=0, pady=5)
        
        guest_btn = ctk.CTkButton(frame, text="Continue as Guest", fg_color="gray30", hover_color="gray20",
                                  command=self.handle_guest)
        guest_btn.grid(row=6, column=0, pady=(20, 30))
        
        return frame
        
    def create_signup_frame(self):
        frame = ctk.CTkFrame(self)
        frame.grid_columnconfigure(0, weight=1)
        
        title = ctk.CTkLabel(frame, text="Create Account", font=ctk.CTkFont(size=24, weight="bold"))
        title.grid(row=0, column=0, pady=(30, 20))
        
        self.signup_email = ctk.CTkEntry(frame, placeholder_text="Email", width=250)
        self.signup_email.grid(row=1, column=0, pady=10)
        
        self.signup_username = ctk.CTkEntry(frame, placeholder_text="Username", width=250)
        self.signup_username.grid(row=2, column=0, pady=10)
        
        self.signup_password = ctk.CTkEntry(frame, placeholder_text="Password", show="*", width=250)
        self.signup_password.grid(row=3, column=0, pady=10)
        
        self.signup_error = ctk.CTkLabel(frame, text="", text_color="red")
        self.signup_error.grid(row=4, column=0)
        
        signup_btn = ctk.CTkButton(frame, text="Sign Up", command=self.handle_signup, width=250)
        signup_btn.grid(row=5, column=0, pady=(10, 5))
        
        switch_login_btn = ctk.CTkButton(frame, text="Back to Login", fg_color="transparent", 
                                         command=self.show_login)
        switch_login_btn.grid(row=6, column=0, pady=(5, 30))
        
        return frame
        
    def create_verify_frame(self):
        frame = ctk.CTkFrame(self)
        frame.grid_columnconfigure(0, weight=1)
        
        title = ctk.CTkLabel(frame, text="Verify Email", font=ctk.CTkFont(size=24, weight="bold"))
        title.grid(row=0, column=0, pady=(30, 10))
        
        desc = ctk.CTkLabel(frame, text="Check terminal for mock verification code")
        desc.grid(row=1, column=0, pady=(0, 20))
        
        self.verify_code_entry = ctk.CTkEntry(frame, placeholder_text="6-digit code", width=250)
        self.verify_code_entry.grid(row=2, column=0, pady=10)
        
        self.verify_error = ctk.CTkLabel(frame, text="", text_color="red")
        self.verify_error.grid(row=3, column=0)
        
        verify_btn = ctk.CTkButton(frame, text="Verify", command=self.handle_verify, width=250)
        verify_btn.grid(row=4, column=0, pady=(10, 30))
        
        return frame

    def handle_login(self):
        email = self.login_email.get()
        pwd = self.login_password.get()
        
        if not email or not pwd:
            self.login_error.configure(text="Fill all fields")
            return
            
        success, msg = login(email, pwd)
        if success:
            self.on_success()
        elif msg == "Not verified":
            self.show_verify(email)
            self.verify_error.configure(text="Account not verified. Try again.")
        else:
            self.login_error.configure(text=msg)

    def handle_signup(self):
        email = self.signup_email.get()
        uname = self.signup_username.get()
        pwd = self.signup_password.get()
        
        if not email or not uname or not pwd:
            self.signup_error.configure(text="Fill all fields")
            return
            
        if create_user(email, uname, pwd):
            self.show_verify(email)
            self.cleanup_signup()
        else:
            self.signup_error.configure(text="Email already exists")
            
    def handle_verify(self):
        code = self.verify_code_entry.get()
        if verify_code(self.current_verify_email, code):
            # Code valid, now we can log them in properly 
            # (By asking them to login, or forcing login)
            self.show_login()
            self.login_email.delete(0, 'end')
            self.login_email.insert(0, self.current_verify_email)
            self.login_error.configure(text="Verified! Please log in.", text_color="green")
        else:
            self.verify_error.configure(text="Invalid code")

    def handle_guest(self):
        login_guest()
        self.on_success()
        
    def cleanup_signup(self):
        self.signup_email.delete(0, 'end')
        self.signup_username.delete(0, 'end')
        self.signup_password.delete(0, 'end')
        self.signup_error.configure(text="")
