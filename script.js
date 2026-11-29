console.log("Welcome to AXENTRA!");

// Homepage Login button
const loginButton = document.querySelector(".login-btn");

if (loginButton) {
    loginButton.addEventListener("click", function () {
        window.location.href = "login.html";
    });
}

// Login form connected to Flask backend
const loginForm = document.getElementById("loginForm");

if (loginForm) {
    loginForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        const emailInput = document.getElementById("email");
        const passwordInput = document.getElementById("password");
        const message = document.getElementById("loginMessage");
        const submitBtn = loginForm.querySelector(".login-submit");

        const email = emailInput ? emailInput.value.trim() : "";
        const password = passwordInput ? passwordInput.value : "";

        if (!email || !password) {
            message.textContent = "Please enter both email and password.";
            message.style.color = "#ff6b6b";
            return;
        }

        // Set loading state
        const originalBtnHTML = submitBtn ? submitBtn.innerHTML : "Login →";
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.style.opacity = "0.7";
            submitBtn.innerHTML = "Signing in... <span>⏳</span>";
        }
        message.textContent = "Signing in...";
        message.style.color = "#7c7cff";

        // Wakeup notification timer if request takes > 3.5 seconds (Render cold start)
        const wakeupTimer = setTimeout(function () {
            if (message && message.textContent.startsWith("Signing in")) {
                message.textContent = "Connecting to backend (cloud server may be waking up, please wait)...";
                message.style.color = "#f9a825";
            }
        }, 3500);

        const API = (typeof window !== "undefined" && (window.AXENTRA_API_URL || (window.getAxentraApiUrl && window.getAxentraApiUrl()))) || "http://127.0.0.1:5000";

        // 30-second timeout controller
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 30000);

        try {
            const response = await fetch(`${API}/api/login`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                credentials: "include",
                body: JSON.stringify({ email, password }),
                signal: controller.signal
            });

            clearTimeout(wakeupTimer);
            clearTimeout(timeoutId);

            let data = {};
            try {
                data = await response.json();
            } catch (_) {
                data = { message: "Server returned non-JSON response (" + response.status + ")" };
            }

            if (!response.ok) {
                const errMsg = data.message || data.error || "Login failed. Check your credentials.";
                message.textContent = errMsg;
                message.style.color = "#ff6b6b";
                if (submitBtn) {
                    submitBtn.disabled = false;
                    submitBtn.style.opacity = "1";
                    submitBtn.innerHTML = originalBtnHTML;
                }
                return;
            }

            message.textContent = "Login successful! Redirecting...";
            message.style.color = "#4caf50";

            // Cache user info for instant client-side rendering
            try {
                if (data.user) {
                    localStorage.setItem("axentra_user", JSON.stringify(data.user));
                }
                if (data.role) {
                    localStorage.setItem("axentra_role", data.role);
                }
            } catch (_) {}

            const dashboards = {
                Admin: "dashboard.html",
                Manager: "manager-dashboard.html",
                Employee: "employee-dashboard.html"
            };

            const destination = dashboards[data.role];

            if (!destination) {
                message.textContent = "Your account has an unassigned role. Contact administrator.";
                message.style.color = "#ff6b6b";
                if (submitBtn) {
                    submitBtn.disabled = false;
                    submitBtn.style.opacity = "1";
                    submitBtn.innerHTML = originalBtnHTML;
                }
                return;
            }

            // Redirect smoothly
            setTimeout(function () {
                window.location.href = destination;
            }, 400);

        } catch (error) {
            clearTimeout(wakeupTimer);
            clearTimeout(timeoutId);
            console.error("Login error:", error);

            if (error.name === "AbortError") {
                message.textContent = "Connection timed out. The server took too long to respond. Please try again.";
            } else {
                message.textContent = "Cannot connect to AXENTRA server. Please verify backend is running at " + API;
            }
            message.style.color = "#ff6b6b";

            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.style.opacity = "1";
                submitBtn.innerHTML = originalBtnHTML;
            }
        }
    });
}
