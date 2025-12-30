/**
 * LLM Observability Application - Frontend JavaScript
 * Handles chat functionality, API calls, and metrics display
 */

// API Configuration
const API_BASE = '/api';

// DOM Elements
const chatMessages = document.getElementById('chat-messages');
const messageInput = document.getElementById('message-input');
const sendButton = document.getElementById('send-button');
const charCount = document.getElementById('char-count');
const healthStatus = document.getElementById('health-status');

// Metrics elements
const metricRequests = document.getElementById('metric-requests');
const metricTokens = document.getElementById('metric-tokens');
const metricCost = document.getElementById('metric-cost');
const metricBudget = document.getElementById('metric-budget');
const budgetProgress = document.getElementById('budget-progress');
const metricLatency = document.getElementById('metric-latency');
const metricSuccess = document.getElementById('metric-success');
const metricThreats = document.getElementById('metric-threats');
const metricPii = document.getElementById('metric-pii');

// State
let isLoading = false;
let totalRequests = 0;
let successfulRequests = 0;
let latencies = [];
let threatCount = 0;
let piiCount = 0;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    checkHealth();
    loadUsageMetrics();
    setupEventListeners();

    // Refresh metrics every 30 seconds
    setInterval(loadUsageMetrics, 30000);
});

// Event Listeners
function setupEventListeners() {
    sendButton.addEventListener('click', sendMessage);
    messageInput.addEventListener('keydown', handleKeyDown);
    messageInput.addEventListener('input', handleInputChange);
}

function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
}

function handleInputChange() {
    charCount.textContent = messageInput.value.length;
    autoResizeTextarea();
}

function autoResizeTextarea() {
    messageInput.style.height = 'auto';
    messageInput.style.height = Math.min(messageInput.scrollHeight, 200) + 'px';
}

// Health Check
// Health Check
async function checkHealth() {
    try {
        const response = await fetch(`${API_BASE}/health`);
        const data = await response.json();

        const statusDot = healthStatus.querySelector('.status-dot');
        const statusText = healthStatus.querySelector('.status-text');

        if (data.status === 'healthy') {
            statusDot.classList.remove('bg-red-500');
            statusDot.classList.add('bg-emerald-500', 'shadow-[0_0_10px_rgba(16,185,129,0.5)]');
            statusText.textContent = 'Connected';
            statusText.classList.remove('text-zinc-400');
            statusText.classList.add('text-emerald-400');
        } else {
            statusDot.classList.remove('bg-emerald-500', 'shadow-[0_0_10px_rgba(16,185,129,0.5)]');
            statusDot.classList.add('bg-red-500');
            statusText.textContent = 'Unhealthy';
            statusText.classList.add('text-zinc-400');
        }
    } catch (error) {
        const statusDot = healthStatus.querySelector('.status-dot');
        const statusText = healthStatus.querySelector('.status-text');
        statusDot.classList.remove('bg-emerald-500', 'shadow-[0_0_10px_rgba(16,185,129,0.5)]');
        statusDot.classList.add('bg-red-500');
        statusText.textContent = 'Disconnected';
        statusText.classList.add('text-zinc-400');
    }
}

// Load Usage Metrics
async function loadUsageMetrics() {
    try {
        const response = await fetch(`${API_BASE}/usage`);
        const data = await response.json();

        metricRequests.textContent = data.total_requests;
        metricTokens.textContent = formatNumber(data.total_tokens);
        metricCost.textContent = `$${data.total_cost.toFixed(4)}`;
        metricBudget.textContent = `${data.budget_used_pct.toFixed(1)}%`;
        budgetProgress.style.width = `${Math.min(data.budget_used_pct, 100)}%`;

        // Update progress bar color based on usage
        if (data.budget_used_pct >= 90) {
            budgetProgress.style.background = 'linear-gradient(135deg, #ef4444, #dc2626)';
        } else if (data.budget_used_pct >= 70) {
            budgetProgress.style.background = 'linear-gradient(135deg, #f59e0b, #d97706)';
        }
    } catch (error) {
        console.error('Failed to load usage metrics:', error);
    }
}

// Send Message
async function sendMessage() {
    const message = messageInput.value.trim();
    if (!message || isLoading) return;

    // Clear welcome message
    const welcomeMsg = chatMessages.querySelector('.welcome-message');
    if (welcomeMsg) welcomeMsg.remove();

    // Add user message
    addMessage(message, 'user');
    messageInput.value = '';
    charCount.textContent = '0';
    autoResizeTextarea();

    // Show loading
    isLoading = true;
    sendButton.disabled = true;
    const loadingEl = addLoadingMessage();

    totalRequests++;

    try {
        const startTime = Date.now();

        const response = await fetch(`${API_BASE}/chat`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-Request-ID': generateRequestId()
            },
            body: JSON.stringify({ message })
        });

        const latency = Date.now() - startTime;
        latencies.push(latency);

        // Remove loading
        loadingEl.remove();

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Request failed');
        }

        const data = await response.json();
        successfulRequests++;

        // Add assistant message
        addMessage(data.response, 'assistant', {
            tokens: data.input_tokens + data.output_tokens,
            latency: data.latency_ms,
            cost: data.cost,
            security: data.security_status
        });

        // Update metrics
        updateLocalMetrics(data);

        // Check security status
        if (data.security_status === 'flagged') {
            piiCount++;
            metricPii.textContent = piiCount;
        }

    } catch (error) {
        loadingEl.remove();
        addErrorMessage(error.message);

        if (error.message.includes('injection') || error.message.includes('blocked')) {
            threatCount++;
            metricThreats.textContent = threatCount;
        }
    } finally {
        isLoading = false;
        sendButton.disabled = false;
        updateSuccessRate();
        updateLatencyMetric();
    }
}

// Add Message to Chat
function addMessage(text, role, meta = null) {
    const isUser = role === 'user';
    const messageDiv = document.createElement('div');

    // Tailwind classes for layout
    const baseClasses = "flex gap-4 max-w-lg mb-4 animate-[fadeIn_0.3s_ease]";
    const userClasses = "flex-row-reverse ml-auto";
    const assistantClasses = "";

    messageDiv.className = `${baseClasses} ${isUser ? userClasses : assistantClasses}`;

    // Avatar
    const avatarImg = isUser
        ? 'https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?ixlib=rb-4.0.3&auto=format&fit=crop&w=100&q=80'
        : 'https://ui-avatars.com/api/?name=AI&background=10b981&color=fff'; // Emerald/Lime AI avatar

    const avatarHtml = `
        <img src="${avatarImg}" class="w-10 h-10 rounded-full object-cover border ${isUser ? 'border-lime-400' : 'border-zinc-800'}" alt="${role}">
    `;

    // Meta (Latency, Cost, etc.)
    let metaHtml = '';
    if (meta) {
        metaHtml = `
            <div class="flex items-center gap-3 mt-2 text-xs text-zinc-500">
                <span class="flex items-center gap-1"><i data-lucide="zap" class="w-3 h-3"></i> ${meta.latency.toFixed(0)}ms</span>
                <span class="flex items-center gap-1"><i data-lucide="coins" class="w-3 h-3"></i> $${meta.cost.toFixed(6)}</span>
                ${meta.security === 'flagged'
                ? '<span class="text-red-400 flex items-center gap-1"><i data-lucide="alert-triangle" class="w-3 h-3"></i> Flagged</span>'
                : '<span class="text-emerald-500 flex items-center gap-1"><i data-lucide="check" class="w-3 h-3"></i> Clean</span>'}
            </div>
        `;
    }

    // Message Bubble
    // User: Lime background, Dark text
    // Assistant: Dark background, Light text
    const bubbleClasses = isUser
        ? "bg-lime-400 p-4 rounded-2xl rounded-tr-none text-zinc-900 text-sm font-medium leading-relaxed shadow-[0_4px_20px_rgba(163,230,53,0.15)]"
        : "bg-zinc-800 p-4 rounded-2xl rounded-tl-none text-zinc-300 text-sm leading-relaxed border border-zinc-700";

    const contentHtml = `
        <div class="flex flex-col ${isUser ? 'items-end' : 'items-start'}">
            <div class="flex items-baseline gap-2 mb-1 ${isUser ? 'flex-row-reverse' : ''}">
                <span class="text-sm font-medium text-white">${isUser ? 'You' : 'Gemini AI'}</span>
                <span class="text-xs text-zinc-500">${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
            </div>
            <div class="${bubbleClasses}">
                ${escapeHtml(text)}
            </div>
            ${metaHtml}
        </div>
    `;

    messageDiv.innerHTML = isUser ? (contentHtml + avatarHtml) : (avatarHtml + contentHtml);

    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    // Re-initialize icons for new elements
    if (window.lucide) lucide.createIcons();

    return messageDiv;
}

// Add Loading Message
function addLoadingMessage() {
    const loadingDiv = document.createElement('div');
    loadingDiv.className = "flex gap-4 max-w-lg mb-4 animate-pulse";

    loadingDiv.innerHTML = `
        <div class="w-10 h-10 rounded-full bg-zinc-800 border border-zinc-800 flex items-center justify-center">
            <div class="w-4 h-4 border-2 border-lime-400 border-t-transparent rounded-full animate-spin"></div>
        </div>
        <div>
            <div class="flex items-baseline gap-2 mb-1">
                <span class="text-sm font-medium text-white">Gemini AI</span>
                <span class="text-xs text-zinc-500">Thinking...</span>
            </div>
            <div class="bg-zinc-800 p-4 rounded-2xl rounded-tl-none text-zinc-300 text-sm border border-zinc-700 w-32 h-12 flex items-center gap-1">
                <span class="w-2 h-2 bg-zinc-500 rounded-full animate-bounce"></span>
                <span class="w-2 h-2 bg-zinc-500 rounded-full animate-bounce" style="animation-delay: 0.2s"></span>
                <span class="w-2 h-2 bg-zinc-500 rounded-full animate-bounce" style="animation-delay: 0.4s"></span>
            </div>
        </div>
    `;

    chatMessages.appendChild(loadingDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return loadingDiv;
}

// Add Error Message
function addErrorMessage(text) {
    const errorDiv = document.createElement('div');
    errorDiv.className = "flex gap-4 max-w-lg mb-4 justify-center w-full";

    errorDiv.innerHTML = `
        <div class="bg-red-500/10 border border-red-500/50 text-red-200 px-4 py-3 rounded-xl flex items-center gap-3 shadow-lg shadow-red-500/10 backdrop-blur-sm">
            <i data-lucide="alert-circle" class="w-5 h-5 text-red-500"></i>
            <span class="text-sm font-medium">${escapeHtml(text)}</span>
        </div>
    `;

    chatMessages.appendChild(errorDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    if (window.lucide) lucide.createIcons();
}

// Update Local Metrics
function updateLocalMetrics(data) {
    // Refresh server metrics
    loadUsageMetrics();
}

// Update Success Rate
function updateSuccessRate() {
    const rate = totalRequests > 0
        ? ((successfulRequests / totalRequests) * 100).toFixed(1)
        : 100;
    metricSuccess.textContent = `${rate}%`;
}

// Update Latency Metric
function updateLatencyMetric() {
    if (latencies.length > 0) {
        const avg = latencies.reduce((a, b) => a + b, 0) / latencies.length;
        metricLatency.textContent = `${avg.toFixed(0)} ms`;
    }
}

// Utility Functions
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function formatNumber(num) {
    if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
    if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
    return num.toString();
}

function generateRequestId() {
    return 'req_' + Date.now().toString(36) + Math.random().toString(36).substr(2, 9);
}
