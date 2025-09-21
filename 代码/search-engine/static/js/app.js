let currentQuery = '';

// 历史记录管理
let searchHistory = JSON.parse(localStorage.getItem('searchHistory') || '[]');

// 搜索建议相关变量
let suggestionTimer = null;
let currentSuggestions = [];
let selectedSuggestionIndex = -1;

// 页面加载完成后初始化
window.addEventListener('DOMContentLoaded', function() {
    
    // 绑定搜索框事件
    const searchInput = document.getElementById('searchInput');
    if (searchInput) {
        searchInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter' && selectedSuggestionIndex === -1) {
                performSearch();
            }
        });
        
        // 绑定键盘导航
        searchInput.addEventListener('keydown', function(e) {
            if (e.key === 'Enter' && selectedSuggestionIndex === -1) {
                performSearch();
            } else {
                handleKeyNavigation(e);
            }
        });
        
        // 绑定输入事件
        searchInput.addEventListener('input', function() {
            const inputText = this.value.trim();
            selectedSuggestionIndex = -1; // 重置选中索引
            
            if (inputText.length > 0) {
                getSearchSuggestions(inputText);
                hideSearchHistory();
            } else {
                hideSearchSuggestions();
                // 显示搜索历史
                if (searchHistory.length > 0) {
                    showSearchHistory();
                }
            }
        });
        
        // 绑定焦点事件
        searchInput.addEventListener('focus', function() {
            const inputText = this.value.trim();
            if (inputText.length > 0) {
                getSearchSuggestions(inputText);
            } else if (searchHistory.length > 0) {
                showSearchHistory();
            }
        });
        
        // 点击外部隐藏建议和历史
        document.addEventListener('click', function(e) {
            const searchInputContainer = document.querySelector('.search-input-container');
            if (!searchInputContainer.contains(e.target)) {
                hideSearchSuggestions();
                hideSearchHistory();
            }
        });
    }
    
    // 绑定搜索类型改变事件
    document.querySelectorAll('input[name="searchType"]').forEach(radio => {
        radio.addEventListener('change', function() {
            const input = document.getElementById('searchInput');
            const hints = {
                'basic': '请输入搜索关键词，如：教师、管理、技术等...',
                'document': '搜索文档和附件，如：招聘公告、通知等...',
                'phrase': '输入完整短语，如：南开大学教师招聘...',
                'wildcard': '使用通配符，如：*招聘*、教师?、计*工程师...'
            };
            input.placeholder = hints[this.value];
        });
    });
});

// 保存搜索历史
function saveSearchHistory(query) {
    if (!query.trim()) return;
    
    // 移除重复项
    searchHistory = searchHistory.filter(item => item.query !== query);
    
    // 添加到开头
    searchHistory.unshift({
        query: query,
        timestamp: new Date().toISOString()
    });
    
    // 限制数量
    if (searchHistory.length > 10) {
        searchHistory = searchHistory.slice(0, 10);
    }
    
    // 保存到本地存储
    localStorage.setItem('searchHistory', JSON.stringify(searchHistory));
}

// 显示搜索历史
function showSearchHistory() {
    const historyDiv = document.getElementById('searchHistory');
    
    if (searchHistory.length === 0) {
        historyDiv.style.display = 'none';
        return;
    }
    
    let html = '';
    searchHistory.forEach((item, index) => {
        const timeStr = new Date(item.timestamp).toLocaleString();
        html += `
            <div class="search-history-item" onclick="selectHistoryItem('${item.query.replace(/'/g, "\\'")}')">
                <span class="search-history-text">${item.query}</span>
                <div>
                    <span class="search-history-time">${timeStr}</span>
                    <span class="search-history-delete" onclick="event.stopPropagation(); deleteHistoryItem(${index})">✕</span>
                </div>
            </div>
        `;
    });
    
    html += `
        <div class="search-history-clear" onclick="clearSearchHistory()">
            清空搜索历史
        </div>
    `;
    
    historyDiv.innerHTML = html;
    historyDiv.style.display = 'block';
}

// 隐藏搜索历史
function hideSearchHistory() {
    const historyDiv = document.getElementById('searchHistory');
    if (historyDiv) {
        historyDiv.style.display = 'none';
    }
}

// 选择历史项
function selectHistoryItem(query) {
    document.getElementById('searchInput').value = query;
    hideSearchHistory();
    hideSearchSuggestions();
    performSearch();
}

// 删除历史项
function deleteHistoryItem(index) {
    searchHistory.splice(index, 1);
    localStorage.setItem('searchHistory', JSON.stringify(searchHistory));
    showSearchHistory();
}

// 清空搜索历史
function clearSearchHistory() {
    searchHistory = [];
    localStorage.removeItem('searchHistory');
    hideSearchHistory();
}

// 获取搜索建议
function getSearchSuggestions(input) {
    if (suggestionTimer) {
        clearTimeout(suggestionTimer);
    }
    
    suggestionTimer = setTimeout(() => {
        if (input.trim().length === 0) {
            hideSearchSuggestions();
            return;
        }
        
        fetch('/search_suggestions', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ input: input })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                currentSuggestions = data.suggestions;
                displaySearchSuggestions(data.suggestions);
            } else {
                hideSearchSuggestions();
            }
        })
        .catch(error => {
            console.error('获取搜索建议失败:', error);
            hideSearchSuggestions();
        });
    }, 300); // 300ms 防抖
}

// 显示搜索建议
function displaySearchSuggestions(suggestions) {
    const suggestionsDiv = document.getElementById('searchSuggestions');
    
    if (!suggestions || suggestions.length === 0) {
        hideSearchSuggestions();
        return;
    }
    
    let html = '';
    suggestions.forEach((suggestion, index) => {
        const typeClass = `suggestion-type-${suggestion.type}`;
        const typeText = {
            'personal': '个人',
            'smart': '智能',
            'popular': '热门',
            'recent': '最近'
        }[suggestion.type] || suggestion.type;
        
        html += `
            <div class="suggestion-item" onclick="selectSuggestion('${suggestion.text.replace(/'/g, "\\'")}', ${index})">
                <span class="suggestion-text">${highlightMatch(suggestion.text, document.getElementById('searchInput').value)}</span>
                <div>
                    <span class="suggestion-reason">${suggestion.reason}</span>
                    <span class="${typeClass}">${typeText}</span>
                </div>
            </div>
        `;
    });
    
    suggestionsDiv.innerHTML = html;
    suggestionsDiv.style.display = 'block';
    
    // 隐藏搜索历史
    hideSearchHistory();
}

// 隐藏搜索建议
function hideSearchSuggestions() {
    const suggestionsDiv = document.getElementById('searchSuggestions');
    if (suggestionsDiv) {
        suggestionsDiv.style.display = 'none';
    }
    currentSuggestions = [];
    selectedSuggestionIndex = -1;
}

// 选择建议
function selectSuggestion(text, index) {
    document.getElementById('searchInput').value = text;
    hideSearchSuggestions();
    hideSearchHistory();
    
    // 记录选择建议的行为（可选）
    console.log(`用户选择了建议: ${text}, 类型: ${currentSuggestions[index]?.type}`);
    
    // 自动执行搜索
    performSearch();
}

// 高亮匹配文本
function highlightMatch(text, input) {
    if (!input.trim()) return text;
    
    const regex = new RegExp(`(${input.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
    return text.replace(regex, '<span class="highlight">$1</span>');
}

// 键盘导航支持
function handleKeyNavigation(event) {
    const suggestionsDiv = document.getElementById('searchSuggestions');
    const suggestionItems = suggestionsDiv.querySelectorAll('.suggestion-item');
    
    if (suggestionItems.length === 0) return;
    
    switch (event.key) {
        case 'ArrowDown':
            event.preventDefault();
            selectedSuggestionIndex = Math.min(selectedSuggestionIndex + 1, suggestionItems.length - 1);
            updateSelectedSuggestion(suggestionItems);
            break;
            
        case 'ArrowUp':
            event.preventDefault();
            selectedSuggestionIndex = Math.max(selectedSuggestionIndex - 1, -1);
            updateSelectedSuggestion(suggestionItems);
            break;
            
        case 'Enter':
            if (selectedSuggestionIndex >= 0 && selectedSuggestionIndex < suggestionItems.length) {
                event.preventDefault();
                suggestionItems[selectedSuggestionIndex].click();
            }
            break;
            
        case 'Escape':
            hideSearchSuggestions();
            hideSearchHistory();
            selectedSuggestionIndex = -1;
            break;
    }
}

// 更新选中的建议项样式
function updateSelectedSuggestion(suggestionItems) {
    // 清除所有高亮
    suggestionItems.forEach(item => item.style.background = '');
    
    // 高亮当前选中项
    if (selectedSuggestionIndex >= 0) {
        suggestionItems[selectedSuggestionIndex].style.background = '#e3f2fd';
        suggestionItems[selectedSuggestionIndex].scrollIntoView({ block: 'nearest' });
    }
}

// 执行搜索（默认启用个性化）
function performSearch() {
    const query = document.getElementById('searchInput').value.trim();
    if (!query) {
        showStatus('请输入搜索关键词', 'error');
        return;
    }
    
    const searchType = document.querySelector('input[name="searchType"]:checked').value;
    
    // 隐藏建议和历史
    hideSearchSuggestions();
    hideSearchHistory();
    
    // 保存到搜索历史
    saveSearchHistory(query);
    
    currentQuery = query;
    
    // 默认启用个性化推荐（用户看不到控制按钮）
    const personalization = true;
    
    showStatus('搜索中...', 'info');
    
    fetch('/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
            query: query, 
            type: searchType,
            personalization: personalization
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            displayResults(data.results, searchType, query, data.personalized);
            hideStatus();
        } else {
            showStatus(data.error || '搜索失败', 'error');
        }
    })
    .catch(error => {
        console.error('搜索错误:', error);
        showStatus('网络错误，请重试', 'error');
    });
}

// 显示搜索结果
function displayResults(results, searchType, query, isPersonalized = false) {
    const resultsDiv = document.getElementById('results');
    
    if (results.length === 0) {
        resultsDiv.innerHTML = `
            <div class="no-results">
                <div class="icon">😔</div>
                <h3>没有找到相关结果</h3>
                <p>尝试使用其他关键词或搜索类型</p>
            </div>
        `;
        return;
    }

    let typeIcon = {'basic': '🔍', 'document': '📄', 'phrase': '📝', 'wildcard': '🌟'}[searchType] || '🔍';
    
    let html = `
        <h3>
            找到 ${results.length} 条相关结果
            ${isPersonalized ? '<span class="personalized-badge">个性化推荐</span>' : ''}
        </h3>
    `;
    
    results.forEach((result, index) => {
        let title = result.title || '无标题';
        let description = result.description || '暂无描述';
        
        if (result.highlight) {
            if (result.highlight.title && result.highlight.title[0]) {
                title = result.highlight.title[0];
            }
            if (result.highlight.description && result.highlight.description[0]) {
                description = result.highlight.description[0];
            }
        }
        
        title = title.replace(/<mark>/g, '<span class="highlight">').replace(/<\/mark>/g, '</span>');
        description = description.replace(/<mark>/g, '<span class="highlight">').replace(/<\/mark>/g, '</span>');
        
        // 计算个性化标识
        let personalizedInfo = '';
        if (isPersonalized && (result.personalization_score > 0 || result.final_score)) {
            let badges = [];
            if (result.click_boost > 0) {
                badges.push(`点击偏好: +${result.click_boost.toFixed(2)}`);
            }
            if (result.keyword_boost > 0) {
                badges.push(`关键词匹配: +${result.keyword_boost.toFixed(2)}`);
            }
            personalizedInfo = `
                <div class="result-personalization">
                    <span>总评分: ${(result.final_score || result.score || 0).toFixed(2)}</span>
                    <span>${badges.join(' | ')}</span>
                </div>
            `;
        }
        
        html += `
            <div class="result-item">
                <div class="result-title">${title}</div>
                <div class="result-url"><a href="${result.url}" target="_blank" onclick="logClick('${query}', '${result.url}', '${title.replace(/'/g, "\\'")}', ${index})">${result.url}</a></div>
                <div class="result-snippet">${description}</div>
                <div class="result-meta">
                    <div>
                        ${result.location || '未知'} | 
                        ${result.category || '未分类'} | 
                        ${result.crawl_time || '未知时间'}
                    </div>
                    <div class="result-actions">
                        <a href="/cache/${result.id || result._id}" target="_blank" class="cache-link" onclick="logClick('${query}', '/cache/${result.id || result._id}', 'cache-${title.replace(/'/g, "\\'")}', ${index})">
                            网页快照
                        </a>
                    </div>
                </div>
                ${personalizedInfo}
            </div>
        `;
    });
    
    resultsDiv.innerHTML = html;
}

// 记录点击行为
function logClick(query, url, title, position) {
    fetch('/log_click', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            query: query,
            url: url,
            title: title,
            position: position
        })
    }).catch(error => console.log('记录点击失败:', error));
}

// 简化的状态显示函数
function showStatus(message, type) {
    // 只显示错误和info状态，不显示success状态
    if (type === 'success') return;
    
    const statusDiv = document.getElementById('status');
    if (statusDiv) {
        statusDiv.textContent = message;
        statusDiv.className = `status ${type}`;
        statusDiv.style.display = 'block';
    }
}

function hideStatus() {
    const statusDiv = document.getElementById('status');
    if (statusDiv) {
        statusDiv.style.display = 'none';
    }
}

// 切换页面部分
function showSection(section) {
    // 更新导航标签
    document.querySelectorAll('.nav-tab').forEach(tab => {
        tab.classList.remove('active');
    });
    event.target.classList.add('active');
    
    // 显示对应部分
    if (section === 'search') {
        document.getElementById('searchSection').style.display = 'block';
        document.getElementById('logsSection').style.display = 'none';
        document.getElementById('preferencesSection').style.display = 'none';
    } else if (section === 'logs') {
        document.getElementById('searchSection').style.display = 'none';
        document.getElementById('logsSection').style.display = 'block';
        document.getElementById('preferencesSection').style.display = 'none';
        loadLogs();
    } else if (section === 'preferences') {
        document.getElementById('searchSection').style.display = 'none';
        document.getElementById('logsSection').style.display = 'none';
        document.getElementById('preferencesSection').style.display = 'block';
        loadPreferences();
    }
}

// 加载统计信息
function loadLogs() {
    document.getElementById('statsContent').innerHTML = '<div class="loading">加载统计数据中</div>';
    
    fetch('/stats')
    .then(response => response.json())
    .then(data => {
        displayStats(data);
    })
    .catch(error => {
        document.getElementById('statsContent').innerHTML = '<div class="status error">加载统计数据失败</div>';
    });
}

// 显示统计信息
function displayStats(stats) {
    const html = `
        <div class="stats-grid">
            <div class="stats-card">
                <h3>搜索概览</h3>
                <div class="stats-item">
                    <span>总搜索次数</span>
                    <strong>${stats.total_searches}</strong>
                </div>
            </div>
            
            <div class="stats-card">
                <h3>热门搜索词</h3>
                ${stats.popular_queries.map(item => `
                    <div class="stats-item">
                        <span>${item[0]}</span>
                        <strong>${item[1]} 次</strong>
                    </div>
                `).join('')}
            </div>
            
            <div class="stats-card">
                <h3>搜索类型统计</h3>
                ${stats.search_types.map(item => `
                    <div class="stats-item">
                        <span>${getSearchTypeName(item[0])}</span>
                        <strong>${item[1]} 次</strong>
                    </div>
                `).join('')}
            </div>
        </div>
        
        <div class="logs-table">
            <table>
                <thead>
                    <tr>
                        <th>时间</th>
                        <th>搜索词</th>
                        <th>搜索类型</th>
                        <th>结果数量</th>
                    </tr>
                </thead>
                <tbody>
                    ${stats.recent_searches.map(log => `
                        <tr>
                            <td>${new Date(log[0]).toLocaleString()}</td>
                            <td>${log[1]}</td>
                            <td>${getSearchTypeName(log[2])}</td>
                            <td>${log[3]}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        </div>
    `;
    
    document.getElementById('statsContent').innerHTML = html;
}

// 加载个性化偏好
function loadPreferences() {
    document.getElementById('preferencesContent').innerHTML = '<div class="loading">加载偏好数据中</div>';
    
    fetch('/get_preferences')
    .then(response => response.json())
    .then(data => {
        displayPreferences(data.preferences);
    })
    .catch(error => {
        document.getElementById('preferencesContent').innerHTML = '<div class="status error">加载偏好数据失败</div>';
    });
}

// 显示个性化偏好
function displayPreferences(preferences) {
    if (!preferences || Object.keys(preferences).length === 0) {
        document.getElementById('preferencesContent').innerHTML = `
            <div class="no-preferences">
                <h3>个性化偏好</h3>
                <p>您还没有个性化偏好数据，开始搜索和点击来建立您的偏好吧！</p>
            </div>
        `;
        return;
    }
    
    const html = `
        <div class="preference-card">
            <h3>搜索关键词偏好</h3>
            <div class="preference-list">
                ${preferences.preferred_keywords?.map(keyword => 
                    `<span class="preference-tag">${keyword}</span>`
                ).join('') || '<span style="color: #666;">暂无数据</span>'}
            </div>
        </div>
        
        <div class="preference-card">
            <h3>点击内容偏好</h3>
            <div class="preference-list">
                ${preferences.clicked_content_keywords?.map(keyword => 
                    `<span class="preference-tag">${keyword}</span>`
                ).join('') || '<span style="color: #666;">暂无数据</span>'}
            </div>
        </div>
        
        <div class="preference-card">
            <h3>类别偏好</h3>
            <div class="preference-list">
                ${preferences.preferred_categories?.map(category => 
                    `<span class="preference-tag">${category}</span>`
                ).join('') || '<span style="color: #666;">暂无数据</span>'}
            </div>
        </div>
        
        <div class="preference-card">
            <h3>地点偏好</h3>
            <div class="preference-list">
                ${preferences.preferred_locations?.map(location => 
                    `<span class="preference-tag">${location}</span>`
                ).join('') || '<span style="color: #666;">暂无数据</span>'}
            </div>
        </div>
        
        <div class="preference-card">
            <h3>搜索行为分析</h3>
            <div class="stats-item">
                <span>平均点击位置</span>
                <strong>${preferences.click_position_bias?.toFixed(1) || '0.0'}</strong>
            </div>
            <div class="preference-list">
                ${Object.entries(preferences.search_type_preference || {}).map(([type, count]) => 
                    `<span class="preference-tag">${getSearchTypeName(type)}: ${count}次</span>`
                ).join('')}
            </div>
        </div>
        
        <div style="text-align: center; margin-top: 20px;">
            <button onclick="clearAllPreferences()" class="clear-preferences-btn">清除所有偏好数据</button>
        </div>
    `;
    
    document.getElementById('preferencesContent').innerHTML = html;
}

// 清除所有偏好
function clearAllPreferences() {
    if (confirm('确定要清除所有个性化偏好数据吗？此操作不可恢复。')) {
        fetch('/clear_preferences', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                alert('偏好数据已清除');
                loadPreferences(); // 重新加载
            } else {
                alert('清除失败: ' + (data.error || '未知错误'));
            }
        })
        .catch(error => {
            console.error('清除偏好失败:', error);
            alert('网络错误，请重试');
        });
    }
}

// 获取搜索类型名称
function getSearchTypeName(type) {
    const types = {
        'basic': '基本搜索',
        'document': '文档搜索',
        'phrase': '短语搜索',
        'wildcard': '通配符搜索'
    };
    return types[type] || type;
}