// AXENTRA Admin Dashboard Scripts
const API = (typeof window !== "undefined" && (window.AXENTRA_API_URL || (window.getAxentraApiUrl && window.getAxentraApiUrl()))) || "http://127.0.0.1:5000";

document.addEventListener("DOMContentLoaded", function () {
    // 1. Load authenticated admin user profile
    loadAdminProfile();

    // 2. Load live metrics from MySQL database
    loadAdminLiveStats();

    // 3. Load notifications and setup bell
    loadAdminNotifications();
    setupNotificationSystem();

    // 4. Setup Workload range selector
    setupWorkloadFilter();

    // 5. Setup logout handler
    setupLogout();
});

// Load admin name and role from /api/me
async function loadAdminProfile() {
    try {
        const response = await fetch(`${API}/api/me`, {
            method: "GET",
            credentials: "include"
        });

        if (response.ok) {
            const data = await response.json();
            const profileStrong = document.querySelector(".profile strong");
            const profileSmall = document.querySelector(".profile small");
            const profileImg = document.querySelector(".profile-img");

            if (profileStrong && data.name) {
                profileStrong.textContent = data.name;
            }
            if (profileSmall && data.role) {
                profileSmall.textContent = data.role;
            }
            if (profileImg && data.name) {
                const parts = data.name.trim().split(" ");
                const initials = parts.length > 1
                    ? (parts[0][0] + parts[parts.length - 1][0]).toUpperCase()
                    : parts[0].slice(0, 2).toUpperCase();
                profileImg.textContent = initials || "AD";
            }
        }
    } catch (e) {
        console.warn("Backend offline or unreachable:", e);
    }
}

// Load real organizational stats from MySQL backend
async function loadAdminLiveStats() {
    try {
        const response = await fetch(`${API}/api/admin/stats`, {
            method: "GET",
            credentials: "include"
        });

        if (!response.ok) return;

        const data = await response.json();

        // Update stats cards
        const empEl = document.getElementById("adminTotalEmployees");
        const tasksEl = document.getElementById("adminActiveTasks");
        const pendingEl = document.getElementById("adminPendingTasks");
        const perfEl = document.getElementById("adminPerformance");
        const completedBadge = document.getElementById("adminCompletedCount");

        if (empEl) empEl.textContent = data.total_employees ?? "--";
        if (tasksEl) tasksEl.textContent = data.total_tasks ?? "--";
        if (pendingEl) pendingEl.textContent = (data.pending_tasks + data.in_progress_tasks) ?? "--";
        if (perfEl) perfEl.textContent = (data.completion_rate ?? 0) + "%";
        if (completedBadge) completedBadge.textContent = `↑ ${data.completed_tasks} completed`;

        // Update Recent Activity list
        const activityList = document.getElementById("adminRecentActivityList");
        if (activityList && Array.isArray(data.recent_activities) && data.recent_activities.length > 0) {
            activityList.innerHTML = data.recent_activities.map(act => {
                const dotColor = act.type === "manager_update" ? "orange-dot" : "cyan-dot";
                return `
                    <div class="activity">
                        <div class="activity-dot ${dotColor}"></div>
                        <div>
                            <strong>${escapeHTML(act.title)}</strong>
                            <p>${escapeHTML(act.message)}</p>
                            <small>${escapeHTML(act.time || "Recently")}</small>
                        </div>
                    </div>
                `;
            }).join("");
        } else if (activityList && Array.isArray(data.recent_tasks) && data.recent_tasks.length > 0) {
            activityList.innerHTML = data.recent_tasks.map(t => `
                <div class="activity">
                    <div class="activity-dot purple-dot"></div>
                    <div>
                        <strong>Task: ${escapeHTML(t.title)}</strong>
                        <p>Assigned to ${escapeHTML(t.employee_name)} · Status: ${escapeHTML(t.status)}</p>
                        <small>Due: ${escapeHTML(t.deadline || "—")}</small>
                    </div>
                </div>
            `).join("");
        }
    } catch (e) {
        console.warn("Could not load admin stats:", e);
    }
}

// Notifications handling
async function loadAdminNotifications() {
    try {
        const response = await fetch(`${API}/api/notifications`, {
            method: "GET",
            credentials: "include"
        });

        if (!response.ok) return;

        const data = await response.json();
        const badge = document.getElementById("adminNotifBadge");
        const list = document.getElementById("adminNotifList");

        if (badge) {
            if (data.unread_count > 0) {
                badge.textContent = data.unread_count;
                badge.style.display = "inline-block";
            } else {
                badge.style.display = "none";
            }
        }

        if (list) {
            if (data.notifications && data.notifications.length > 0) {
                list.innerHTML = data.notifications.map(n => `
                    <div style="background:${n.is_read ? '#1e293b' : '#312e81'}; padding:10px 12px; border-radius:8px; font-size:12px; border-left:3px solid ${n.is_read ? '#64748b' : '#818cf8'};">
                        <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
                            <strong style="color:#f8fafc;">${escapeHTML(n.title)}</strong>
                            <small style="color:#94a3b8;">${escapeHTML(n.created_at)}</small>
                        </div>
                        <p style="color:#cbd5e1; margin:0; line-height:1.4;">${escapeHTML(n.message)}</p>
                        <small style="color:#a5b4fc; margin-top:3px; display:inline-block;">From: ${escapeHTML(n.sender_name || 'System')}</small>
                    </div>
                `).join("");
            } else {
                list.innerHTML = '<p style="color:#94a3b8; font-size:13px; text-align:center; padding:10px;">No notifications yet</p>';
            }
        }
    } catch (e) {
        console.warn("Notifications load error:", e);
    }
}

function setupNotificationSystem() {
    const btn = document.getElementById("adminNotifBtn");
    const dropdown = document.getElementById("adminNotifDropdown");
    const markAllBtn = document.getElementById("adminMarkAllRead");

    if (btn && dropdown) {
        btn.addEventListener("click", function (e) {
            e.stopPropagation();
            const isOpen = dropdown.style.display === "block";
            dropdown.style.display = isOpen ? "none" : "block";
            if (!isOpen) {
                loadAdminNotifications();
            }
        });

        document.addEventListener("click", function (e) {
            if (!dropdown.contains(e.target) && e.target !== btn) {
                dropdown.style.display = "none";
            }
        });
    }

    if (markAllBtn) {
        markAllBtn.addEventListener("click", async function () {
            try {
                await fetch(`${API}/api/notifications/read-all`, {
                    method: "PUT",
                    credentials: "include"
                });
                loadAdminNotifications();
            } catch (e) {
                console.warn("Mark all read failed:", e);
            }
        });
    }
}

// Logout handler
function setupLogout() {
    const logoutLink = document.getElementById("adminLogoutLink");
    if (!logoutLink) return;

    logoutLink.addEventListener("click", async function (e) {
        e.preventDefault();
        try {
            await fetch(`${API}/api/logout`, {
                method: "POST",
                credentials: "include"
            });
        } catch (_) {}
        window.location.href = "login.html";
    });
}

// Workload Analytics interactive filter
function setupWorkloadFilter() {
    const rangeSelect = document.querySelector(".analytics-card select");
    const barsContainer = document.querySelector(".chart .bars");

    if (!rangeSelect || !barsContainer) return;

    const dataSets = {
        "Last 7 Days": [
            { day: "Mon", height: "55%" },
            { day: "Tue", height: "68%" },
            { day: "Wed", height: "62%" },
            { day: "Thu", height: "78%" },
            { day: "Fri", height: "72%" },
            { day: "Sat", height: "45%" },
            { day: "Sun", height: "35%" }
        ],
        "Last 30 Days": [
            { day: "W1", height: "64%" },
            { day: "W2", height: "76%" },
            { day: "W3", height: "82%" },
            { day: "W4", height: "71%" }
        ]
    };

    rangeSelect.addEventListener("change", function () {
        const selected = rangeSelect.value;
        const set = dataSets[selected] || dataSets["Last 7 Days"];

        barsContainer.innerHTML = set.map(item => `
            <div class="bar-box">
                <div class="bar" style="height:${item.height}"></div>
                <span>${item.day}</span>
            </div>
        `).join("");
    });
}

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    }[char]));
}
