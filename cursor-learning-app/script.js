// Todo App - Learning Cursor AI
// This is a simple todo application demonstrating modern JavaScript practices

class TodoApp {
    constructor() {
        // Check if we're loading a shared list from URL
        this.todos = this.loadSharedList() || this.loadTodos();
        this.currentFilter = 'all';
        this.currentCategory = '';
        this.editingId = null;
        this.darkMode = this.loadDarkMode();
        this.initializeElements();
        this.attachEventListeners();
        this.applyDarkMode();
        this.render();
    }

    initializeElements() {
        this.todoInput = document.getElementById('todoInput');
        this.categorySelect = document.getElementById('categorySelect');
        this.prioritySelect = document.getElementById('prioritySelect');
        this.dueDateInput = document.getElementById('dueDateInput');
        this.tagsInput = document.getElementById('tagsInput');
        this.addBtn = document.getElementById('addBtn');
        this.todoList = document.getElementById('todoList');
        this.taskCount = document.getElementById('taskCount');
        this.emptyState = document.getElementById('emptyState');
        this.clearCompletedBtn = document.getElementById('clearCompleted');
        this.filterBtns = document.querySelectorAll('.filter-btn');
        this.categoryFilterBtns = document.querySelectorAll('.category-filter-btn');
        this.darkModeToggle = document.getElementById('darkModeToggle');
        this.themeIcon = this.darkModeToggle.querySelector('.theme-icon');
        this.recurrenceSelect = document.getElementById('recurrenceSelect');
        this.downloadBtn = document.getElementById('downloadBtn');
        this.shareBtn = document.getElementById('shareBtn');
        this.shareModal = document.getElementById('shareModal');
        this.shareUrlInput = document.getElementById('shareUrlInput');
        this.copyUrlBtn = document.getElementById('copyUrlBtn');
        this.closeModal = document.querySelector('.close-modal');
    }

    attachEventListeners() {
        // Add task on button click
        this.addBtn.addEventListener('click', () => this.addTodo());
        
        // Add task on Enter key
        this.todoInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                this.addTodo();
            }
        });

        // Filter buttons
        this.filterBtns.forEach(btn => {
            btn.addEventListener('click', (e) => {
                this.currentFilter = e.target.dataset.filter;
                this.updateFilterButtons();
                this.render();
            });
        });

        // Clear completed
        this.clearCompletedBtn.addEventListener('click', () => this.clearCompleted());

        // Category filter buttons
        this.categoryFilterBtns.forEach(btn => {
            btn.addEventListener('click', (e) => {
                this.currentCategory = e.target.dataset.category;
                this.updateCategoryFilterButtons();
                this.render();
            });
        });

        // Dark mode toggle
        this.darkModeToggle.addEventListener('click', () => this.toggleDarkMode());

        // Download button
        this.downloadBtn.addEventListener('click', () => this.downloadList());

        // Share button
        this.shareBtn.addEventListener('click', () => this.showShareModal());

        // Copy URL button
        this.copyUrlBtn.addEventListener('click', () => this.copyShareUrl());

        // Close modal
        this.closeModal.addEventListener('click', () => {
            this.shareModal.style.display = 'none';
        });

        // Close modal when clicking outside
        window.addEventListener('click', (e) => {
            if (e.target === this.shareModal) {
                this.shareModal.style.display = 'none';
            }
        });
    }

    addTodo() {
        const text = this.todoInput.value.trim();
        if (text === '') return;

        const tags = this.tagsInput.value
            .split(',')
            .map(tag => tag.trim())
            .filter(tag => tag.length > 0);

        const recurrence = this.recurrenceSelect.value || null;

        const todo = {
            id: Date.now(),
            text: text,
            completed: false,
            category: this.categorySelect.value || null,
            priority: this.prioritySelect.value,
            dueDate: this.dueDateInput.value || null,
            tags: tags,
            recurrence: recurrence,
            recurrenceDate: recurrence ? this.calculateNextRecurrenceDate(recurrence, this.dueDateInput.value) : null,
            createdAt: new Date().toISOString()
        };

        this.todos.push(todo);
        this.todoInput.value = '';
        this.dueDateInput.value = '';
        this.tagsInput.value = '';
        this.categorySelect.value = '';
        this.prioritySelect.value = 'medium';
        this.recurrenceSelect.value = '';
        this.saveTodos();
        this.render();
    }

    toggleTodo(id) {
        const todo = this.todos.find(t => t.id === id);
        if (todo) {
            const wasCompleted = todo.completed;
            todo.completed = !todo.completed;
            
            // If marking as completed and it's a recurring task, create next occurrence
            if (!wasCompleted && todo.completed && todo.recurrence) {
                this.createNextRecurrence(todo);
            }
            
            this.saveTodos();
            this.render();
        }
    }

    createNextRecurrence(todo) {
        const nextDate = this.calculateNextRecurrenceDate(todo.recurrence, todo.dueDate || todo.recurrenceDate);
        
        const newTodo = {
            id: Date.now(),
            text: todo.text,
            completed: false,
            category: todo.category,
            priority: todo.priority,
            dueDate: nextDate,
            tags: [...todo.tags],
            recurrence: todo.recurrence,
            recurrenceDate: this.calculateNextRecurrenceDate(todo.recurrence, nextDate),
            createdAt: new Date().toISOString()
        };

        this.todos.push(newTodo);
    }

    calculateNextRecurrenceDate(recurrence, baseDate) {
        if (!baseDate) {
            baseDate = new Date().toISOString().split('T')[0];
        }
        
        const date = new Date(baseDate);
        
        switch (recurrence) {
            case 'daily':
                date.setDate(date.getDate() + 1);
                break;
            case 'weekly':
                date.setDate(date.getDate() + 7);
                break;
            case 'monthly':
                date.setMonth(date.getMonth() + 1);
                break;
        }
        
        return date.toISOString().split('T')[0];
    }

    deleteTodo(id) {
        this.todos = this.todos.filter(t => t.id !== id);
        this.saveTodos();
        this.render();
    }

    startEdit(id) {
        this.editingId = id;
        this.render();
    }

    cancelEdit() {
        this.editingId = null;
        this.render();
    }

    saveEdit(id) {
        const todo = this.todos.find(t => t.id === id);
        if (!todo) return;

        const editContainer = document.querySelector(`[data-edit-id="${id}"]`);
        if (!editContainer) return;

        const textInput = editContainer.querySelector('.edit-text-input');
        const categorySelect = editContainer.querySelector('.edit-category-select');
        const prioritySelect = editContainer.querySelector('.edit-priority-select');
        const dueDateInput = editContainer.querySelector('.edit-due-date-input');
        const tagsInput = editContainer.querySelector('.edit-tags-input');
        const recurrenceSelect = editContainer.querySelector('.edit-recurrence-select');

        todo.text = textInput.value.trim();
        todo.category = categorySelect.value || null;
        todo.priority = prioritySelect.value;
        todo.dueDate = dueDateInput.value || null;
        todo.recurrence = recurrenceSelect.value || null;
        todo.recurrenceDate = todo.recurrence ? this.calculateNextRecurrenceDate(todo.recurrence, todo.dueDate) : null;
        
        const tags = tagsInput.value
            .split(',')
            .map(tag => tag.trim())
            .filter(tag => tag.length > 0);
        todo.tags = tags;

        this.editingId = null;
        this.saveTodos();
        this.render();
    }

    clearCompleted() {
        this.todos = this.todos.filter(t => !t.completed);
        this.saveTodos();
        this.render();
    }

    getFilteredTodos() {
        let filtered;
        switch (this.currentFilter) {
            case 'active':
                filtered = this.todos.filter(t => !t.completed);
                break;
            case 'completed':
                filtered = this.todos.filter(t => t.completed);
                break;
            default:
                filtered = this.todos;
        }

        // Filter by category
        if (this.currentCategory) {
            filtered = filtered.filter(t => (t.category || '') === this.currentCategory);
        }
        
        // Sort by priority (high > medium > low) and then by due date
        return filtered.sort((a, b) => {
            const priorityOrder = { high: 3, medium: 2, low: 1 };
            const aPriority = a.priority || 'medium';
            const bPriority = b.priority || 'medium';
            const priorityDiff = priorityOrder[bPriority] - priorityOrder[aPriority];
            if (priorityDiff !== 0) return priorityDiff;
            
            // If priorities are equal, sort by due date
            if (a.dueDate && b.dueDate) {
                return new Date(a.dueDate) - new Date(b.dueDate);
            }
            if (a.dueDate) return -1;
            if (b.dueDate) return 1;
            return 0;
        });
    }

    updateFilterButtons() {
        this.filterBtns.forEach(btn => {
            if (btn.dataset.filter === this.currentFilter) {
                btn.classList.add('active');
            } else {
                btn.classList.remove('active');
            }
        });
    }

    updateCategoryFilterButtons() {
        this.categoryFilterBtns.forEach(btn => {
            if (btn.dataset.category === this.currentCategory) {
                btn.classList.add('active');
            } else {
                btn.classList.remove('active');
            }
        });
    }

    updateStats() {
        const activeCount = this.todos.filter(t => !t.completed).length;
        const totalCount = this.todos.length;
        this.taskCount.textContent = `${activeCount} of ${totalCount} tasks remaining`;
    }

    render() {
        const filteredTodos = this.getFilteredTodos();
        
        // Clear the list
        this.todoList.innerHTML = '';

        // Show empty state if no todos
        if (filteredTodos.length === 0) {
            this.emptyState.classList.add('show');
        } else {
            this.emptyState.classList.remove('show');
        }

        // Render todos
        filteredTodos.forEach(todo => {
            const li = document.createElement('li');
            const priority = todo.priority || 'medium';
            const category = todo.category || '';
            const isEditing = this.editingId === todo.id;
            
            li.className = `todo-item priority-${priority} ${todo.completed ? 'completed' : ''} ${category ? `category-${category}` : ''}`;
            li.setAttribute('data-edit-id', todo.id);
            
            if (isEditing) {
                // Edit mode
                const dueDate = todo.dueDate || '';
                const tagsText = (todo.tags || []).join(', ');
                
                li.innerHTML = `
                    <div class="edit-mode">
                        <input 
                            type="text" 
                            class="edit-text-input" 
                            value="${this.escapeHtml(todo.text)}"
                            placeholder="Task text"
                        >
                        <div class="edit-options">
                            <select class="edit-category-select">
                                <option value="">No Category</option>
                                <option value="work" ${category === 'work' ? 'selected' : ''}>Work</option>
                                <option value="personal" ${category === 'personal' ? 'selected' : ''}>Personal</option>
                                <option value="shopping" ${category === 'shopping' ? 'selected' : ''}>Shopping</option>
                                <option value="health" ${category === 'health' ? 'selected' : ''}>Health</option>
                                <option value="study" ${category === 'study' ? 'selected' : ''}>Study</option>
                                <option value="other" ${category === 'other' ? 'selected' : ''}>Other</option>
                            </select>
                            <select class="edit-priority-select">
                                <option value="low" ${priority === 'low' ? 'selected' : ''}>Low</option>
                                <option value="medium" ${priority === 'medium' ? 'selected' : ''}>Medium</option>
                                <option value="high" ${priority === 'high' ? 'selected' : ''}>High</option>
                            </select>
                            <input type="date" class="edit-due-date-input" value="${dueDate}">
                            <input 
                                type="text" 
                                class="edit-tags-input" 
                                value="${this.escapeHtml(tagsText)}"
                                placeholder="Tags (comma separated)"
                            >
                            <select class="edit-recurrence-select">
                                <option value="">No Recurrence</option>
                                <option value="daily" ${todo.recurrence === 'daily' ? 'selected' : ''}>Daily</option>
                                <option value="weekly" ${todo.recurrence === 'weekly' ? 'selected' : ''}>Weekly</option>
                                <option value="monthly" ${todo.recurrence === 'monthly' ? 'selected' : ''}>Monthly</option>
                            </select>
                        </div>
                        <div class="edit-actions">
                            <button class="save-btn" onclick="app.saveEdit(${todo.id})">Save</button>
                            <button class="cancel-btn" onclick="app.cancelEdit()">Cancel</button>
                        </div>
                    </div>
                `;
            } else {
                // Display mode
                const dueDate = todo.dueDate ? new Date(todo.dueDate) : null;
                const isOverdue = dueDate && dueDate < new Date() && !todo.completed;
                const dueDateText = dueDate 
                    ? this.formatDate(dueDate) 
                    : '';
                const tags = todo.tags || [];
                const recurrence = todo.recurrence || '';
                
                li.innerHTML = `
                    <input 
                        type="checkbox" 
                        class="todo-checkbox" 
                        ${todo.completed ? 'checked' : ''}
                        onchange="app.toggleTodo(${todo.id})"
                    >
                    <div class="todo-content">
                        <span class="todo-text">${this.escapeHtml(todo.text)}</span>
                        <div class="todo-meta">
                            ${category ? `<span class="category-badge category-${category}">${this.formatCategory(category)}</span>` : ''}
                            <span class="priority-badge priority-${priority}">${priority.toUpperCase()}</span>
                            ${dueDateText ? `<span class="due-date ${isOverdue ? 'overdue' : ''}">📅 ${dueDateText}</span>` : ''}
                            ${recurrence ? `<span class="recurrence-badge">🔄 ${recurrence.toUpperCase()}</span>` : ''}
                            ${tags.length > 0 ? `<div class="tags-container">${tags.map(tag => `<span class="tag">#${this.escapeHtml(tag)}</span>`).join('')}</div>` : ''}
                        </div>
                    </div>
                    <div class="todo-actions">
                        <button class="edit-btn" onclick="app.startEdit(${todo.id})">Edit</button>
                        <button class="delete-btn" onclick="app.deleteTodo(${todo.id})">Delete</button>
                    </div>
                `;
            }
            
            this.todoList.appendChild(li);
        });

        this.updateStats();
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    formatDate(date) {
        const today = new Date();
        const tomorrow = new Date(today);
        tomorrow.setDate(tomorrow.getDate() + 1);
        
        const dateStr = date.toDateString();
        const todayStr = today.toDateString();
        const tomorrowStr = tomorrow.toDateString();
        
        if (dateStr === todayStr) return 'Today';
        if (dateStr === tomorrowStr) return 'Tomorrow';
        
        return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: date.getFullYear() !== today.getFullYear() ? 'numeric' : undefined });
    }

    formatCategory(category) {
        return category.charAt(0).toUpperCase() + category.slice(1);
    }

    saveTodos() {
        localStorage.setItem('todos', JSON.stringify(this.todos));
    }

    loadTodos() {
        const stored = localStorage.getItem('todos');
        return stored ? JSON.parse(stored) : [];
    }

    loadDarkMode() {
        const stored = localStorage.getItem('darkMode');
        return stored === 'true';
    }

    toggleDarkMode() {
        this.darkMode = !this.darkMode;
        this.applyDarkMode();
        this.saveDarkMode();
    }

    applyDarkMode() {
        if (this.darkMode) {
            document.body.classList.add('dark-mode');
            this.themeIcon.textContent = '☀️';
        } else {
            document.body.classList.remove('dark-mode');
            this.themeIcon.textContent = '🌙';
        }
    }

    saveDarkMode() {
        localStorage.setItem('darkMode', this.darkMode.toString());
    }

    downloadList() {
        const data = this.generateDocumentContent();
        const blob = new Blob([data], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `todo-list-${new Date().toISOString().split('T')[0]}.txt`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }

    generateDocumentContent() {
        const activeTodos = this.todos.filter(t => !t.completed);
        const completedTodos = this.todos.filter(t => t.completed);
        const now = new Date();
        
        let content = `MY TODO LIST\n`;
        content += `Generated: ${now.toLocaleString()}\n`;
        content += `\n${'='.repeat(50)}\n\n`;
        content += `SUMMARY\n`;
        content += `Total Tasks: ${this.todos.length}\n`;
        content += `Active: ${activeTodos.length}\n`;
        content += `Completed: ${completedTodos.length}\n`;
        content += `\n${'='.repeat(50)}\n\n`;
        
        if (activeTodos.length > 0) {
            content += `ACTIVE TASKS\n`;
            content += `${'-'.repeat(50)}\n\n`;
            activeTodos.forEach((todo, index) => {
                content += `${index + 1}. ${todo.text}\n`;
                if (todo.category) content += `   Category: ${this.formatCategory(todo.category)}\n`;
                content += `   Priority: ${todo.priority.toUpperCase()}\n`;
                if (todo.dueDate) {
                    const dueDate = new Date(todo.dueDate);
                    content += `   Due: ${dueDate.toLocaleDateString()}\n`;
                }
                if (todo.recurrence) {
                    content += `   Recurrence: ${todo.recurrence.toUpperCase()}\n`;
                }
                if (todo.tags && todo.tags.length > 0) {
                    content += `   Tags: ${todo.tags.join(', ')}\n`;
                }
                content += `\n`;
            });
        }
        
        if (completedTodos.length > 0) {
            content += `\n${'='.repeat(50)}\n\n`;
            content += `COMPLETED TASKS\n`;
            content += `${'-'.repeat(50)}\n\n`;
            completedTodos.forEach((todo, index) => {
                content += `${index + 1}. ${todo.text} ✓\n`;
                if (todo.category) content += `   Category: ${this.formatCategory(todo.category)}\n`;
                content += `   Priority: ${todo.priority.toUpperCase()}\n`;
                if (todo.dueDate) {
                    const dueDate = new Date(todo.dueDate);
                    content += `   Due: ${dueDate.toLocaleDateString()}\n`;
                }
                content += `\n`;
            });
        }
        
        return content;
    }

    showShareModal() {
        const shareUrl = this.generateShareUrl();
        this.shareUrlInput.value = shareUrl;
        this.shareModal.style.display = 'block';
    }

    generateShareUrl() {
        const data = encodeURIComponent(JSON.stringify(this.todos));
        const baseUrl = window.location.origin + window.location.pathname;
        return `${baseUrl}?share=${data}`;
    }

    loadSharedList() {
        const urlParams = new URLSearchParams(window.location.search);
        const shareData = urlParams.get('share');
        
        if (shareData) {
            try {
                const todos = JSON.parse(decodeURIComponent(shareData));
                // Save shared list to localStorage
                localStorage.setItem('todos', JSON.stringify(todos));
                // Clean URL
                window.history.replaceState({}, document.title, window.location.pathname);
                return todos;
            } catch (e) {
                console.error('Error loading shared list:', e);
                return null;
            }
        }
        return null;
    }

    async copyShareUrl() {
        try {
            await navigator.clipboard.writeText(this.shareUrlInput.value);
            
            const originalText = this.copyUrlBtn.textContent;
            this.copyUrlBtn.textContent = 'Copied!';
            this.copyUrlBtn.style.background = '#4caf50';
            
            setTimeout(() => {
                this.copyUrlBtn.textContent = originalText;
                this.copyUrlBtn.style.background = '';
            }, 2000);
        } catch (err) {
            // Fallback for older browsers
            this.shareUrlInput.select();
            this.shareUrlInput.setSelectionRange(0, 99999);
            document.execCommand('copy');
            
            const originalText = this.copyUrlBtn.textContent;
            this.copyUrlBtn.textContent = 'Copied!';
            this.copyUrlBtn.style.background = '#4caf50';
            
            setTimeout(() => {
                this.copyUrlBtn.textContent = originalText;
                this.copyUrlBtn.style.background = '';
            }, 2000);
        }
    }
}

// Initialize the app when the page loads
const app = new TodoApp();

