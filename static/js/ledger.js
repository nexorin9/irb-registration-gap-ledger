/**
 * Ledger Table JavaScript
 * 表格排序、筛选功能
 */

(function() {
    'use strict';

    /**
     * 表格排序功能
     */
    window.sortTable = function(tableId, columnIndex, dataType) {
        const table = document.getElementById(tableId);
        if (!table) return;

        const tbody = table.querySelector('tbody');
        const rows = Array.from(tbody.querySelectorAll('tr'));

        const isAsc = table.dataset.sortOrder !== 'asc';
        table.dataset.sortOrder = isAsc ? 'asc' : 'desc';

        rows.sort(function(a, b) {
            const aValue = a.cells[columnIndex].textContent.trim();
            const bValue = b.cells[columnIndex].textContent.trim();

            let comparison = 0;

            if (dataType === 'number') {
                comparison = parseFloat(aValue) - parseFloat(bValue);
            } else if (dataType === 'severity') {
                const severityOrder = { '高': 0, '中': 1, '低': 2 };
                comparison = (severityOrder[aValue] || 3) - (severityOrder[bValue] || 3);
            } else {
                comparison = aValue.localeCompare(bValue, 'zh-CN');
            }

            return isAsc ? comparison : -comparison;
        });

        rows.forEach(function(row) {
            tbody.appendChild(row);
        });
    };

    /**
     * 表格筛选功能
     */
    window.filterTable = function(tableId, searchText, columnIndex) {
        const table = document.getElementById(tableId);
        if (!table) return;

        const rows = table.querySelectorAll('tbody tr');
        const searchLower = searchText.toLowerCase();

        rows.forEach(function(row) {
            const cellValue = row.cells[columnIndex].textContent.toLowerCase();
            if (cellValue.includes(searchLower)) {
                row.style.display = '';
            } else {
                row.style.display = 'none';
            }
        });
    };

    /**
     * 添加表头排序点击事件
     */
    window.initTableSorting = function(tableId) {
        const table = document.getElementById(tableId);
        if (!table) return;

        const headers = table.querySelectorAll('th');
        headers.forEach(function(header, index) {
            if (header.querySelector('.sort-icon')) return;

            const sortIcon = document.createElement('span');
            sortIcon.className = 'sort-icon';
            sortIcon.style.cssText = 'margin-left: 0.25rem; opacity: 0.3; cursor: pointer;';
            sortIcon.textContent = '↕';
            header.appendChild(sortIcon);

            header.style.cursor = 'pointer';
            header.addEventListener('click', function() {
                const dataType = index === 0 || index === 7 ? 'number' : 'text';
                if (index === 7) {
                    sortTable(tableId, index, 'severity');
                } else {
                    sortTable(tableId, index, dataType);
                }
                updateSortIcons(header, sortIcon);
            });
        });
    };

    function updateSortIcons(activeHeader, activeIcon) {
        const allIcons = document.querySelectorAll('.sort-icon');
        allIcons.forEach(function(icon) {
            icon.textContent = '↕';
            icon.style.opacity = '0.3';
        });
        const table = activeHeader.closest('table');
        const isAsc = table.dataset.sortOrder === 'asc';
        activeIcon.textContent = isAsc ? '↑' : '↓';
        activeIcon.style.opacity = '1';
    }

    /**
     * 高亮显示搜索关键词
     */
    window.highlightSearch = function(text, keyword) {
        if (!keyword) return text;
        const regex = new RegExp('(' + keyword + ')', 'gi');
        return text.replace(regex, '<mark style="background: yellow; padding: 0 2px;">$1</mark>');
    };

    /**
     * 显示通知消息
     */
    window.showNotification = function(message, type) {
        type = type || 'info';
        const notification = document.createElement('div');
        notification.className = 'alert alert-' + type;
        notification.style.cssText = 'position: fixed; top: 20px; right: 20px; z-index: 1000; max-width: 300px; animation: slideIn 0.3s ease;';
        notification.textContent = message;

        document.body.appendChild(notification);

        setTimeout(function() {
            notification.style.animation = 'slideOut 0.3s ease';
            setTimeout(function() {
                document.body.removeChild(notification);
            }, 300);
        }, 3000);
    };

    // 添加动画样式
    const style = document.createElement('style');
    style.textContent = `
        @keyframes slideIn {
            from { transform: translateX(100%); opacity: 0; }
            to { transform: translateX(0); opacity: 1; }
        }
        @keyframes slideOut {
            from { transform: translateX(0); opacity: 1; }
            to { transform: translateX(100%); opacity: 0; }
        }
    `;
    document.head.appendChild(style);

    /**
     * 格式化日期时间
     */
    window.formatDateTime = function(dateString) {
        const date = new Date(dateString);
        const year = date.getFullYear();
        const month = String(date.getMonth() + 1).padStart(2, '0');
        const day = String(date.getDate()).padStart(2, '0');
        const hours = String(date.getHours()).padStart(2, '0');
        const minutes = String(date.getMinutes()).padStart(2, '0');
        return year + '-' + month + '-' + day + ' ' + hours + ':' + minutes;
    };

    /**
     * 复制文本到剪贴板
     */
    window.copyToClipboard = function(text) {
        if (navigator.clipboard) {
            navigator.clipboard.writeText(text).then(function() {
                showNotification('已复制到剪贴板', 'success');
            }, function() {
                showNotification('复制失败', 'error');
            });
        } else {
            const textarea = document.createElement('textarea');
            textarea.value = text;
            textarea.style.position = 'fixed';
            textarea.style.opacity = '0';
            document.body.appendChild(textarea);
            textarea.select();
            try {
                document.execCommand('copy');
                showNotification('已复制到剪贴板', 'success');
            } catch (err) {
                showNotification('复制失败', 'error');
            }
            document.body.removeChild(textarea);
        }
    };

    // 页面加载完成后初始化
    document.addEventListener('DOMContentLoaded', function() {
        // 初始化所有表格的排序功能
        ['gapTable', 'batchTable', 'historyTable'].forEach(function(tableId) {
            if (document.getElementById(tableId)) {
                initTableSorting(tableId);
            }
        });
    });

})();
