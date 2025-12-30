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
async function checkHealth() {
    try {
        const response = await fetch(`${API_BASE}/health`);
        const data = await response.json();

        const statusDot = healthStatus.querySelector('.status-dot');
        const statusText = healthStatus.querySelector('.status-text');

        if (data.status === 'healthy') {
            statusDot.classList.add('connected');
            statusText.textContent = 'Connected';
        } else {
            statusDot.classList.add('error');
            statusText.textContent = 'Unhealthy';
        }
    } catch (error) {
        const statusDot = healthStatus.querySelector('.status-dot');
        const statusText = healthStatus.querySelector('.status-text');
        statusDot.classList.add('error');
        statusText.textContent = 'Disconnected';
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
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${role}`;

    const avatar = role === 'user' ? '👤' : '🤖';

    let metaHtml = '';
    if (meta) {
        metaHtml = `
            <div class="message-meta">
                <span>⚡ ${meta.latency.toFixed(0)}ms</span>
                <span>🎫 ${meta.tokens} tokens</span>
                <span>💰 $${meta.cost.toFixed(6)}</span>
                ${meta.security === 'flagged' ? '<span>⚠️ Flagged</span>' : '<span>✅ Clean</span>'}
            </div>
        `;
    }

    messageDiv.innerHTML = `
        <div class="message-avatar">${avatar}</div>
        <div class="message-content">
            <div class="message-text">${escapeHtml(text)}</div>
            ${metaHtml}
        </div>
    `;

    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    return messageDiv;
}

// Add Loading Message
function addLoadingMessage() {
    const loadingDiv = document.createElement('div');
    loadingDiv.className = 'message assistant';
    loadingDiv.innerHTML = `
        <div class="message-avatar">🤖</div>
        <div class="message-content">
            <div class="loading-dots">
                <span></span>
                <span></span>
                <span></span>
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
    errorDiv.className = 'message assistant';
    errorDiv.innerHTML = `
        <div class="message-avatar" style="background: linear-gradient(135deg, #ef4444, #dc2626);">⚠️</div>
        <div class="message-content" style="border-color: #ef4444;">
            <div class="message-text" style="color: #ef4444;">Error: ${escapeHtml(text)}</div>
        </div>
    `;
    chatMessages.appendChild(errorDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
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
