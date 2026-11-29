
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

        const email = document.getElementById("email").value.trim();
        const password = document.getElementById("password").value;
        const message = document.getElementById("loginMessage");

        if (!email || !password) {
            message.textContent = "Please enter email and password.";
            message.style.color = "#ff6b6b";
            return;
        }

        message.textContent = "Signing in...";
        message.style.color = "#7c7cff";

        const API = (window.AXENTRA_API_URL || (window.getAxentraApiUrl && window.getAxentraApiUrl())) || "http://127.0.0.1:5000";

        try {
            const response = await fetch(`${API}/api/login`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                credentials: "include",
                body: JSON.stringify({ email, password })
            });

            const data = await response.json();

            if (!response.ok) {
                message.textContent = data.message || "Login failed.";
                message.style.color = "#ff6b6b";
                return;
            }

            message.textContent = "Login successful!";
            message.style.color = "#7c7cff";

            const dashboards = {
                Admin: "dashboard.html",
                Manager: "manager-dashboard.html",
                Employee: "employee-dashboard.html"
            };

            const destination = dashboards[data.role];

            if (!destination) {
                message.textContent = "Your account has an invalid role.";
                message.style.color = "#ff6b6b";
                return;
            }

            window.location.href = destination;

        } catch (error) {
            console.error("Login error:", error);
            message.textContent =
                "Cannot connect to AXENTRA server. Please try again.";
            message.style.color = "#ff6b6b";
        }
    });
}
