/* ============================================
   Python智能学习助手 - 共享脚本
   ============================================ */

// ============ Auth ============
function getToken() {
    return localStorage.getItem('token');
}

function getAuthHeaders() {
    return { 'Authorization': `Bearer ${getToken()}` };
}

// ============ Theme Management ============
function changeTheme(theme) {
    const root = document.documentElement;
    if (theme === 'dark') {
        root.removeAttribute('data-theme');
    } else {
        root.setAttribute('data-theme', theme);
    }
    localStorage.setItem('theme', theme);

    // Update theme picker active state if present
    const themeBtns = document.querySelectorAll('.theme-option');
    themeBtns.forEach(btn => {
        btn.classList.remove('active');
        if (btn.getAttribute('data-theme') === theme) {
            btn.classList.add('active');
        }
    });
}

function initTheme() {
    const savedTheme = localStorage.getItem('theme') || 'dark';
    changeTheme(savedTheme);
}

// ============ Sidebar Toggle ============
function toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('overlay');
    if (!sidebar) return;

    sidebar.classList.toggle('open');
    if (overlay) {
        overlay.classList.toggle('active');
        overlay.onclick = function() {
            sidebar.classList.remove('open');
            overlay.classList.remove('active');
        };
    }
}

// ============ Navigation ============
function navigateTo(url) {
    window.location.href = url;
}

// ============ User Info ============
async function loadUserInfo() {
    const token = getToken();
    if (!token) return;

    try {
        const response = await fetch('/api/me', {
            headers: { 'Authorization': `Bearer ${token}` }
        });
        if (response.ok) {
            const user = await response.json();
            const avatarEl = document.getElementById('userAvatar');
            const nameEl = document.getElementById('username');
            if (avatarEl) avatarEl.textContent = user.username.charAt(0).toUpperCase();
            if (nameEl) nameEl.textContent = user.username;
        }
    } catch (error) {
        console.error('获取用户信息失败:', error);
    }
}

// ============ Logout ============
function logout() {
    if (confirm('确定要退出登录吗？')) {
        localStorage.removeItem('token');
        localStorage.removeItem('user');
        window.location.href = '/login';
    }
}

// ============ Helpers ============
function formatDuration(minutes) {
    if (!minutes || minutes <= 0) return '0分钟';
    const hours = Math.floor(minutes / 60);
    const mins = Math.floor(minutes % 60);
    if (hours > 0 && mins > 0) return `${hours}小时${mins}分钟`;
    if (hours > 0) return `${hours}小时`;
    return `${mins}分钟`;
}

function formatDate(dateStr) {
    if (!dateStr) return '';
    const d = new Date(dateStr);
    return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
}

// ============ Init on load ============
document.addEventListener('DOMContentLoaded', function() {
    initTheme();

    const token = getToken();
    const isAuthPage = window.location.pathname === '/login' || window.location.pathname === '/register' || window.location.pathname === '/';

    if (!token && !isAuthPage) {
        window.location.href = '/login';
        return;
    }

    if (token && !isAuthPage) {
        loadUserInfo();
    }
});
