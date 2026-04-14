"""
主窗口组件
"""
import tkinter as tk
from tkinter import messagebox
from datetime import datetime, timedelta

from models.todo import TodoItem, TodoManager, Category, Priority
from models.storage import Storage
from views.theme import get_theme, toggle_theme, toggle_auto_theme, is_auto_theme_enabled, apply_auto_theme, get_theme_by_time
from views.todo_dialog import TodoDialog
from views.todo_list_item import TodoListItem


class MainWindow:
    """主窗口类"""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("待办管理器")
        self.root.geometry("900x700")
        self.root.minsize(700, 500)
        
        # 窗口置顶设置
        self.topmost = False
        self.root.attributes("-topmost", self.topmost)
        
        # 主题
        self.theme = get_theme()
        
        # 数据
        self.storage = Storage()
        self.todo_manager = TodoManager()
        self.load_data()
        
        # 筛选状态
        self.current_filter = "all"  # all, work, study, life, completed, incomplete
        self.search_keyword = ""
        
        # 排序状态
        self.sort_by = "priority"  # priority, due_date, created_at
        self.sort_reverse = True  # True=降序(高->低,新->旧), False=升序(低->高,旧->新,近->远)
        
        # 批量选择
        self.selected_todos = set()
        
        # 列表项组件缓存
        self.todo_items = {}
        
        # 创建UI
        self._create_menu()
        self._create_toolbar()
        self._create_stats_panel()
        self._create_filter_bar()
        self._create_list_area()
        self._create_status_bar()
        
        # 应用主题
        self._apply_theme()
        
        # 检查到期提醒
        self.root.after(1000, self._check_due_reminders)
        
        # 启动自动主题检查
        self.root.after(1000, self._check_auto_theme)
        
        # 初始化自动主题按钮状态
        self._update_auto_theme_button()
        
        # 绑定窗口关闭
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        
        # 刷新列表
        self.refresh_list()

    def _create_menu(self):
        """创建菜单栏"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # 文件菜单
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="新建待办", command=self._add_todo, accelerator="Ctrl+N")
        file_menu.add_separator()
        file_menu.add_command(label="保存", command=self.save_data, accelerator="Ctrl+S")
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self._on_close)
        
        # 视图菜单
        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="视图", menu=view_menu)
        view_menu.add_checkbutton(label="窗口置顶", command=self._toggle_topmost)
        view_menu.add_separator()
        view_menu.add_checkbutton(label="自动主题模式", command=self._toggle_auto_theme)
        view_menu.add_separator()
        view_menu.add_command(label="切换主题", command=self._toggle_theme)
        
        # 筛选菜单
        filter_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="筛选", menu=filter_menu)
        filter_menu.add_command(label="全部", command=lambda: self._set_filter("all"))
        filter_menu.add_separator()
        filter_menu.add_command(label="工作", command=lambda: self._set_filter("work"))
        filter_menu.add_command(label="学习", command=lambda: self._set_filter("study"))
        filter_menu.add_command(label="生活", command=lambda: self._set_filter("life"))
        filter_menu.add_separator()
        filter_menu.add_command(label="未完成", command=lambda: self._set_filter("incomplete"))
        filter_menu.add_command(label="已完成", command=lambda: self._set_filter("completed"))
        filter_menu.add_separator()
        filter_menu.add_command(label="已逾期", command=lambda: self._set_filter("overdue"))
        filter_menu.add_command(label="今天到期", command=lambda: self._set_filter("today"))
        
        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="关于", command=self._show_about)
        
        # 绑定快捷键
        self.root.bind("<Control-n>", lambda e: self._add_todo())
        self.root.bind("<Control-s>", lambda e: self.save_data())

    def _create_toolbar(self):
        """创建工具栏"""
        colors = self.theme.colors
        
        self.toolbar = tk.Frame(self.root, bg=colors["bg_secondary"], height=50)
        self.toolbar.pack(fill=tk.X)
        self.toolbar.pack_propagate(False)
        
        # 添加按钮
        add_btn = tk.Button(self.toolbar, text="+ 新建待办", command=self._add_todo,
                           font=self.theme.get_font("normal", "bold"),
                           bg=colors["accent"], fg="white",
                           activebackground=colors["accent_hover"],
                           relief=tk.FLAT, cursor="hand2", padx=15)
        add_btn.pack(side=tk.LEFT, padx=15, pady=8)
        
        # 搜索框
        search_frame = tk.Frame(self.toolbar, bg=colors["bg_secondary"])
        search_frame.pack(side=tk.RIGHT, padx=15, pady=8)
        
        self.search_var = tk.StringVar()
        self.search_var.trace("w", self._on_search)
        search_entry = tk.Entry(search_frame, textvariable=self.search_var,
                               font=self.theme.get_font("normal"),
                               bg=colors["bg_primary"], fg=colors["fg_primary"],
                               insertbackground=colors["fg_primary"],
                               relief=tk.FLAT, highlightthickness=1,
                               highlightbackground=colors["border"],
                               highlightcolor=colors["border_focus"],
                               width=25)
        search_entry.pack(side=tk.LEFT, ipady=4)
        
        search_label = tk.Label(search_frame, text="搜索: ",
                               font=self.theme.get_font("normal"),
                               bg=colors["bg_secondary"], fg=colors["fg_primary"])
        search_label.pack(side=tk.LEFT, padx=(0, 5))
        
        # 批量操作按钮
        self._create_batch_operations()

    def _create_batch_operations(self):
        """创建批量操作按钮"""
        colors = self.theme.colors
        
        batch_frame = tk.Frame(self.toolbar, bg=colors["bg_secondary"])
        batch_frame.pack(side=tk.LEFT, padx=15, pady=8)
        
        # 全选按钮
        select_all_btn = tk.Button(batch_frame, text="全选", command=self._select_all,
                                  font=self.theme.get_font("small"),
                                  bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                                  activebackground=colors["accent"],
                                  activeforeground="white",
                                  relief=tk.FLAT, cursor="hand2", padx=10, pady=2)
        select_all_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        # 取消全选按钮
        deselect_all_btn = tk.Button(batch_frame, text="取消全选", command=self._deselect_all,
                                    font=self.theme.get_font("small"),
                                    bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                                    activebackground=colors["accent"],
                                    activeforeground="white",
                                    relief=tk.FLAT, cursor="hand2", padx=10, pady=2)
        deselect_all_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        # 批量标记完成按钮
        batch_complete_btn = tk.Button(batch_frame, text="批量完成", command=self._batch_complete,
                                      font=self.theme.get_font("small"),
                                      bg=colors["success"], fg="white",
                                      activebackground="#388e3c",
                                      activeforeground="white",
                                      relief=tk.FLAT, cursor="hand2", padx=10, pady=2)
        batch_complete_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        # 批量修改分类按钮
        self.batch_category_btn = tk.Menubutton(batch_frame, text="批量分类",
                                               font=self.theme.get_font("small"),
                                               bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                                               activebackground=colors["accent"],
                                               activeforeground="white",
                                               relief=tk.FLAT, cursor="hand2", padx=10, pady=2)
        self.batch_category_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        category_menu = tk.Menu(self.batch_category_btn, tearoff=0)
        self.batch_category_btn.config(menu=category_menu)
        category_menu.add_command(label="工作", command=lambda: self._batch_change_category(Category.WORK))
        category_menu.add_command(label="学习", command=lambda: self._batch_change_category(Category.STUDY))
        category_menu.add_command(label="生活", command=lambda: self._batch_change_category(Category.LIFE))
        
        # 批量删除按钮
        batch_delete_btn = tk.Button(batch_frame, text="批量删除", command=self._batch_delete,
                                    font=self.theme.get_font("small"),
                                    bg=colors["error"], fg="white",
                                    activebackground="#d32f2f",
                                    activeforeground="white",
                                    relief=tk.FLAT, cursor="hand2", padx=10, pady=2)
        batch_delete_btn.pack(side=tk.LEFT)
        
        # 选中计数标签
        self.selected_count_label = tk.Label(batch_frame, text="(已选: 0)",
                                            font=self.theme.get_font("small"),
                                            bg=colors["bg_secondary"], fg=colors["fg_secondary"])
        self.selected_count_label.pack(side=tk.LEFT, padx=(10, 0))
        
        self.batch_buttons = [select_all_btn, deselect_all_btn, batch_complete_btn, batch_delete_btn]

    def _on_select_todo(self, todo_id, selected):
        """选择待办回调"""
        if selected:
            self.selected_todos.add(todo_id)
        else:
            self.selected_todos.discard(todo_id)
        self._update_selected_count()

    def _update_selected_count(self):
        """更新选中数量显示"""
        count = len(self.selected_todos)
        self.selected_count_label.config(text=f"(已选: {count})")

    def _select_all(self):
        """全选当前筛选的待办"""
        todos = self._get_filtered_todos()
        for todo in todos:
            self.selected_todos.add(todo.id)
            if todo.id in self.todo_items:
                self.todo_items[todo.id].set_selected(True)
        self._update_selected_count()

    def _deselect_all(self):
        """取消全选"""
        for todo_id in list(self.selected_todos):
            if todo_id in self.todo_items:
                self.todo_items[todo_id].set_selected(False)
        self.selected_todos.clear()
        self._update_selected_count()

    def _batch_complete(self):
        """批量标记完成"""
        if not self.selected_todos:
            messagebox.showinfo("提示", "请先选择待办事项", parent=self.root)
            return
        
        count = len(self.selected_todos)
        for todo_id in list(self.selected_todos):
            todo = self.todo_manager.get(todo_id)
            if todo:
                todo.mark_complete()
        self.save_data()
        self._deselect_all()
        self.refresh_list()
        self.status_label.config(text=f"已批量标记 {count} 项待办为完成")

    def _batch_change_category(self, category):
        """批量修改分类"""
        if not self.selected_todos:
            messagebox.showinfo("提示", "请先选择待办事项", parent=self.root)
            return
        
        count = len(self.selected_todos)
        for todo_id in list(self.selected_todos):
            self.todo_manager.update(todo_id, category=category)
        self.save_data()
        self._deselect_all()
        self.refresh_list()
        self.status_label.config(text=f"已批量修改 {count} 项待办分类为 {category.value}")

    def _batch_delete(self):
        """批量删除"""
        if not self.selected_todos:
            messagebox.showinfo("提示", "请先选择待办事项", parent=self.root)
            return
        
        count = len(self.selected_todos)
        if messagebox.askyesno("确认删除", f"确定要删除选中的 {count} 项待办吗？", parent=self.root):
            for todo_id in list(self.selected_todos):
                self.todo_manager.delete(todo_id)
            self.save_data()
            self.selected_todos.clear()
            self._update_selected_count()
            self.refresh_list()
            self.status_label.config(text=f"已批量删除 {count} 项待办")

    def _create_stats_panel(self):
        """创建统计面板"""
        colors = self.theme.colors
        
        self.stats_panel = tk.Frame(self.root, bg=colors["bg_primary"], height=90)
        self.stats_panel.pack(fill=tk.X, padx=15, pady=10)
        self.stats_panel.pack_propagate(False)
        
        # 统计卡片容器
        stats_container = tk.Frame(self.stats_panel, bg=colors["bg_primary"])
        stats_container.pack(fill=tk.BOTH, expand=True)
        
        # 总待办数卡片
        self.total_card = self._create_stat_card(stats_container, "总计", "0", colors["accent"])
        self.total_card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        
        # 已完成卡片
        self.completed_card = self._create_stat_card(stats_container, "已完成", "0", colors["success"])
        self.completed_card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        
        # 未完成卡片
        self.incomplete_card = self._create_stat_card(stats_container, "未完成", "0", colors["warning"])
        self.incomplete_card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        
        # 工作分类卡片
        self.work_card = self._create_stat_card(stats_container, "工作", "0", colors["category_work"])
        self.work_card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        
        # 学习分类卡片
        self.study_card = self._create_stat_card(stats_container, "学习", "0", colors["category_study"])
        self.study_card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        
        # 生活分类卡片
        self.life_card = self._create_stat_card(stats_container, "生活", "0", colors["category_life"])
        self.life_card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def _create_stat_card(self, parent, title, value, color):
        """创建单个统计卡片"""
        colors = self.theme.colors
        
        card = tk.Frame(parent, bg=colors["bg_secondary"], relief=tk.FLAT, padx=10, pady=8)
        
        value_label = tk.Label(card, text=value,
                              font=self.theme.get_font("xlarge", "bold"),
                              bg=colors["bg_secondary"], fg=color)
        value_label.pack(anchor=tk.CENTER)
        
        title_label = tk.Label(card, text=title,
                              font=self.theme.get_font("small"),
                              bg=colors["bg_secondary"], fg=colors["fg_secondary"])
        title_label.pack(anchor=tk.CENTER)
        
        card.value_label = value_label
        return card

    def _update_stats(self):
        """更新统计数据"""
        todos = self.todo_manager.get_all()
        
        total = len(todos)
        completed = len([t for t in todos if t.completed])
        incomplete = total - completed
        work = len([t for t in todos if t.category == Category.WORK])
        study = len([t for t in todos if t.category == Category.STUDY])
        life = len([t for t in todos if t.category == Category.LIFE])
        
        self.total_card.value_label.config(text=str(total))
        self.completed_card.value_label.config(text=str(completed))
        self.incomplete_card.value_label.config(text=str(incomplete))
        self.work_card.value_label.config(text=str(work))
        self.study_card.value_label.config(text=str(study))
        self.life_card.value_label.config(text=str(life))

    def _create_filter_bar(self):
        """创建筛选栏"""
        colors = self.theme.colors
        
        self.filter_bar = tk.Frame(self.root, bg=colors["bg_primary"], height=40)
        self.filter_bar.pack(fill=tk.X)
        self.filter_bar.pack_propagate(False)
        
        # 筛选按钮
        filters = [
            ("全部", "all"),
            ("工作", "work"),
            ("学习", "study"),
            ("生活", "life"),
            ("未完成", "incomplete"),
            ("已完成", "completed"),
        ]
        
        self.filter_buttons = {}
        for label, filter_key in filters:
            btn = tk.Button(self.filter_bar, text=label,
                           command=lambda k=filter_key: self._set_filter(k),
                           font=self.theme.get_font("small"),
                           bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                           activebackground=colors["accent"],
                           activeforeground="white",
                           relief=tk.FLAT, cursor="hand2", padx=12, pady=2)
            btn.pack(side=tk.LEFT, padx=(15 if filter_key == "all" else 5, 0), pady=8)
            self.filter_buttons[filter_key] = btn
        
        # 自动主题按钮
        self.auto_theme_btn = tk.Button(self.filter_bar, text="自动主题: 关", command=self._toggle_auto_theme,
                                        font=self.theme.get_font("small"),
                                        bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                                        activebackground=colors["accent"],
                                        activeforeground="white",
                                        relief=tk.FLAT, cursor="hand2", padx=12, pady=2)
        self.auto_theme_btn.pack(side=tk.RIGHT, padx=(15, 5), pady=8)
        
        # 主题切换按钮
        self.theme_btn = tk.Button(self.filter_bar, text="切换主题", command=self._toggle_theme,
                                  font=self.theme.get_font("small"),
                                  bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                                  activebackground=colors["accent"],
                                  activeforeground="white",
                                  relief=tk.FLAT, cursor="hand2", padx=12, pady=2)
        self.theme_btn.pack(side=tk.RIGHT, padx=(5, 15), pady=8)
        
        # 置顶按钮
        self.topmost_btn = tk.Button(self.filter_bar, text="置顶", command=self._toggle_topmost,
                                    font=self.theme.get_font("small"),
                                    bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                                    activebackground=colors["accent"],
                                    activeforeground="white",
                                    relief=tk.FLAT, cursor="hand2", padx=12, pady=2)
        self.topmost_btn.pack(side=tk.RIGHT, padx=5, pady=8)
        
        # 排序下拉菜单
        self._create_sort_menu()
        
        self._update_filter_buttons()

    def _create_sort_menu(self):
        """创建排序菜单"""
        colors = self.theme.colors
        
        sort_frame = tk.Frame(self.filter_bar, bg=colors["bg_primary"])
        sort_frame.pack(side=tk.LEFT, padx=15, pady=8)
        
        sort_label = tk.Label(sort_frame, text="排序: ",
                             font=self.theme.get_font("small"),
                             bg=colors["bg_primary"], fg=colors["fg_primary"])
        sort_label.pack(side=tk.LEFT)
        
        # 排序按钮菜单
        self.sort_btn = tk.Menubutton(sort_frame, text="优先级 ↓",
                                      font=self.theme.get_font("small"),
                                      bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                                      activebackground=colors["accent"],
                                      activeforeground="white",
                                      relief=tk.FLAT, cursor="hand2", padx=12, pady=2)
        self.sort_btn.pack(side=tk.LEFT)
        
        sort_menu = tk.Menu(self.sort_btn, tearoff=0)
        self.sort_btn.config(menu=sort_menu)
        
        # 优先级排序
        sort_menu.add_command(label="优先级 (高→低)", command=lambda: self._set_sort("priority", True))
        sort_menu.add_command(label="优先级 (低→高)", command=lambda: self._set_sort("priority", False))
        sort_menu.add_separator()
        # 截止日期排序
        sort_menu.add_command(label="截止日期 (近→远)", command=lambda: self._set_sort("due_date", False))
        sort_menu.add_command(label="截止日期 (远→近)", command=lambda: self._set_sort("due_date", True))
        sort_menu.add_separator()
        # 创建时间排序
        sort_menu.add_command(label="创建时间 (新→旧)", command=lambda: self._set_sort("created_at", True))
        sort_menu.add_command(label="创建时间 (旧→新)", command=lambda: self._set_sort("created_at", False))
        
        self._update_sort_button_text()

    def _set_sort(self, sort_by, reverse):
        """设置排序规则"""
        self.sort_by = sort_by
        self.sort_reverse = reverse
        self._update_sort_button_text()
        self.refresh_list()

    def _update_sort_button_text(self):
        """更新排序按钮文本"""
        sort_labels = {
            ("priority", True): "优先级 ↓",
            ("priority", False): "优先级 ↑",
            ("due_date", False): "日期 ↑",
            ("due_date", True): "日期 ↓",
            ("created_at", True): "创建 ↓",
            ("created_at", False): "创建 ↑",
        }
        text = sort_labels.get((self.sort_by, self.sort_reverse), "排序")
        self.sort_btn.config(text=text)

    def _create_list_area(self):
        """创建列表区域"""
        colors = self.theme.colors
        
        # 创建Canvas和滚动条
        self.canvas_frame = tk.Frame(self.root, bg=colors["bg_primary"])
        self.canvas_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 15))
        
        self.canvas = tk.Canvas(self.canvas_frame, bg=colors["bg_primary"],
                               highlightthickness=0)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        scrollbar = tk.Scrollbar(self.canvas_frame, command=self.canvas.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.config(yscrollcommand=scrollbar.set)
        
        # 创建内容框架
        self.list_frame = tk.Frame(self.canvas, bg=colors["bg_primary"])
        self.canvas_window = self.canvas.create_window((0, 0), window=self.list_frame,
                                                      anchor=tk.NW, width=self.canvas.winfo_width())
        
        # 绑定事件
        self.list_frame.bind("<Configure>", self._on_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _create_status_bar(self):
        """创建状态栏"""
        colors = self.theme.colors
        
        self.status_bar = tk.Frame(self.root, bg=colors["bg_secondary"], height=25)
        self.status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        self.status_bar.pack_propagate(False)
        
        self.status_label = tk.Label(self.status_bar, text="就绪",
                                    font=self.theme.get_font("small"),
                                    bg=colors["bg_secondary"], fg=colors["fg_secondary"])
        self.status_label.pack(side=tk.LEFT, padx=15)
        
        self.count_label = tk.Label(self.status_bar, text="",
                                   font=self.theme.get_font("small"),
                                   bg=colors["bg_secondary"], fg=colors["fg_secondary"])
        self.count_label.pack(side=tk.RIGHT, padx=15)

    def _apply_theme(self):
        """应用主题到所有组件"""
        colors = self.theme.colors
        self.root.configure(bg=colors["bg_primary"])
        
        # 更新工具栏
        self.toolbar.config(bg=colors["bg_secondary"])
        for widget in self.toolbar.winfo_children():
            if isinstance(widget, tk.Frame):
                widget.config(bg=colors["bg_secondary"])
                for child in widget.winfo_children():
                    if isinstance(child, tk.Label):
                        child.config(bg=colors["bg_secondary"], fg=colors["fg_primary"])
                    elif isinstance(child, tk.Entry):
                        child.config(bg=colors["bg_primary"], fg=colors["fg_primary"],
                                    insertbackground=colors["fg_primary"],
                                    highlightbackground=colors["border"],
                                    highlightcolor=colors["border_focus"])
                    elif isinstance(child, tk.Button):
                        if child.cget("text") == "批量删除":
                            child.config(bg=colors["error"], fg="white")
                        elif child.cget("text") == "批量完成":
                            child.config(bg=colors["success"], fg="white")
                        else:
                            child.config(bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                                        activebackground=colors["accent"], activeforeground="white")
                    elif isinstance(child, tk.Menubutton):
                        child.config(bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                                    activebackground=colors["accent"], activeforeground="white")
            elif isinstance(widget, tk.Button):
                widget.config(bg=colors["accent"], fg="white",
                             activebackground=colors["accent_hover"])
        
        # 更新筛选栏
        self.filter_bar.config(bg=colors["bg_primary"])
        special_buttons = [self.theme_btn, self.auto_theme_btn, self.topmost_btn]
        for widget in self.filter_bar.winfo_children():
            if isinstance(widget, tk.Button) and widget not in special_buttons:
                widget.config(bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                             activebackground=colors["accent"], activeforeground="white")
            elif isinstance(widget, tk.Frame):
                widget.config(bg=colors["bg_primary"])
                for child in widget.winfo_children():
                    if isinstance(child, tk.Label):
                        child.config(bg=colors["bg_primary"], fg=colors["fg_primary"])
                    elif isinstance(child, tk.Menubutton):
                        child.config(bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                                    activebackground=colors["accent"], activeforeground="white")
        
        # 单独更新特殊按钮
        self._update_auto_theme_button()
        self.theme_btn.config(bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                             activebackground=colors["accent"], activeforeground="white")
        self.topmost_btn.config(bg=colors["bg_tertiary"], fg=colors["fg_primary"],
                               activebackground=colors["accent"], activeforeground="white")
        
        # 更新统计面板
        self.stats_panel.config(bg=colors["bg_primary"])
        for container in self.stats_panel.winfo_children():
            if isinstance(container, tk.Frame):
                container.config(bg=colors["bg_primary"])
                for card in container.winfo_children():
                    if isinstance(card, tk.Frame):
                        card.config(bg=colors["bg_secondary"])
                        for label in card.winfo_children():
                            if isinstance(label, tk.Label):
                                label.config(bg=colors["bg_secondary"])
                        # 更新颜色
                        card.value_label.config(fg=colors["accent"] if card == self.total_card else
                                               colors["success"] if card == self.completed_card else
                                               colors["warning"] if card == self.incomplete_card else
                                               colors["category_work"] if card == self.work_card else
                                               colors["category_study"] if card == self.study_card else
                                               colors["category_life"])
        
        # 更新列表区域
        self.canvas_frame.config(bg=colors["bg_primary"])
        self.canvas.config(bg=colors["bg_primary"])
        self.list_frame.config(bg=colors["bg_primary"])
        
        # 更新状态栏
        self.status_bar.config(bg=colors["bg_secondary"])
        self.status_label.config(bg=colors["bg_secondary"], fg=colors["fg_secondary"])
        self.count_label.config(bg=colors["bg_secondary"], fg=colors["fg_secondary"])

    def _update_filter_buttons(self):
        """更新筛选按钮状态"""
        colors = self.theme.colors
        for key, btn in self.filter_buttons.items():
            if key == self.current_filter:
                btn.config(bg=colors["accent"], fg="white")
            else:
                btn.config(bg=colors["bg_tertiary"], fg=colors["fg_primary"])

    def _set_filter(self, filter_key):
        """设置筛选条件"""
        self.current_filter = filter_key
        self._update_filter_buttons()
        self.refresh_list()

    def _on_search(self, *args):
        """搜索回调"""
        self.search_keyword = self.search_var.get().strip()
        self.refresh_list()

    def _get_filtered_todos(self):
        """获取筛选后的待办列表"""
        todos = self.todo_manager.get_all()
        
        # 应用分类筛选
        if self.current_filter == "work":
            todos = [t for t in todos if t.category == Category.WORK]
        elif self.current_filter == "study":
            todos = [t for t in todos if t.category == Category.STUDY]
        elif self.current_filter == "life":
            todos = [t for t in todos if t.category == Category.LIFE]
        elif self.current_filter == "completed":
            todos = [t for t in todos if t.completed]
        elif self.current_filter == "incomplete":
            todos = [t for t in todos if not t.completed]
        elif self.current_filter == "overdue":
            todos = [t for t in todos if t.is_overdue()]
        elif self.current_filter == "today":
            todos = [t for t in todos if t.is_due_today()]
        
        # 应用搜索
        if self.search_keyword:
            keyword = self.search_keyword.lower()
            todos = [t for t in todos if (
                keyword in t.title.lower() or
                keyword in t.description.lower() or
                keyword in t.category.value.lower()
            )]
        
        # 按用户选择的规则排序
        if self.sort_by == "priority":
            priority_order = {Priority.HIGH: 3, Priority.MEDIUM: 2, Priority.LOW: 1}
            todos.sort(key=lambda t: (t.completed, -priority_order.get(t.priority, 0) if self.sort_reverse else priority_order.get(t.priority, 0)))
        elif self.sort_by == "due_date":
            def get_date(todo):
                if todo.due_date:
                    try:
                        return datetime.strptime(todo.due_date, "%Y-%m-%d")
                    except ValueError:
                        pass
                return datetime.max
            todos.sort(key=lambda t: (t.completed, get_date(t)), reverse=self.sort_reverse)
        elif self.sort_by == "created_at":
            todos.sort(key=lambda t: (t.completed, t.created_at), reverse=self.sort_reverse)
        
        return todos

    def refresh_list(self):
        """刷新待办列表"""
        # 清除现有组件
        for widget in self.list_frame.winfo_children():
            widget.destroy()
        self.todo_items.clear()
        
        # 获取筛选后的待办
        todos = self._get_filtered_todos()
        
        if not todos:
            # 显示空状态
            empty_label = tk.Label(self.list_frame, text="暂无待办事项",
                                  font=self.theme.get_font("large"),
                                  bg=self.theme.colors["bg_primary"],
                                  fg=self.theme.colors["fg_secondary"])
            empty_label.pack(pady=50)
            
            if self.search_keyword:
                empty_label.config(text=f"未找到包含 \"{self.search_keyword}\" 的待办")
            elif self.current_filter != "all":
                filter_names = {
                    "work": "工作", "study": "学习", "life": "生活",
                    "completed": "已完成", "incomplete": "未完成",
                    "overdue": "已逾期", "today": "今天到期"
                }
                empty_label.config(text=f"暂无 {filter_names.get(self.current_filter, '')} 待办")
        else:
            # 创建列表项
            for todo in todos:
                item = TodoListItem(self.list_frame, todo,
                                   on_toggle=self._toggle_todo,
                                   on_edit=self._edit_todo,
                                   on_delete=self._delete_todo,
                                   on_select=self._on_select_todo,
                                   selected=todo.id in self.selected_todos)
                item.pack(fill=tk.X, pady=(0, 8))
                self.todo_items[todo.id] = item
        
        # 更新统计面板
        self._update_stats()
        
        # 更新状态栏
        total = len(self.todo_manager.get_all())
        completed = len(self.todo_manager.get_completed())
        incomplete = total - completed
        self.count_label.config(text=f"总计: {total} | 未完成: {incomplete} | 已完成: {completed}")
        
        # 更新Canvas滚动区域
        self.list_frame.update_idletasks()
        self.canvas.config(scrollregion=self.canvas.bbox("all"))

    def _add_todo(self):
        """添加待办"""
        dialog = TodoDialog(self.root, title="添加待办")
        result = dialog.show()
        
        if result:
            todo = TodoItem(
                title=result["title"],
                category=result["category"],
                priority=result["priority"],
                due_date=result["due_date"],
                description=result["description"]
            )
            self.todo_manager.add(todo)
            self.save_data()
            self.refresh_list()
            self.status_label.config(text=f"已添加: {todo.title}")

    def _edit_todo(self, todo_id):
        """编辑待办"""
        todo = self.todo_manager.get(todo_id)
        if not todo:
            return
        
        dialog = TodoDialog(self.root, todo=todo, title="编辑待办")
        result = dialog.show()
        
        if result:
            self.todo_manager.update(todo_id, **result)
            self.save_data()
            self.refresh_list()
            self.status_label.config(text=f"已更新: {result['title']}")

    def _delete_todo(self, todo_id):
        """删除待办"""
        todo = self.todo_manager.get(todo_id)
        if not todo:
            return
        
        if messagebox.askyesno("确认删除", f"确定要删除待办 \"{todo.title}\" 吗？"):
            self.todo_manager.delete(todo_id)
            self.save_data()
            self.refresh_list()
            self.status_label.config(text=f"已删除: {todo.title}")

    def _toggle_todo(self, todo_id):
        """切换完成状态"""
        todo = self.todo_manager.get(todo_id)
        if todo:
            if todo.completed:
                todo.mark_incomplete()
                self.status_label.config(text=f"标记为未完成: {todo.title}")
            else:
                todo.mark_complete()
                self.status_label.config(text=f"标记为完成: {todo.title}")
            self.save_data()
            self.refresh_list()

    def _toggle_topmost(self):
        """切换窗口置顶"""
        self.topmost = not self.topmost
        self.root.attributes("-topmost", self.topmost)
        self.topmost_btn.config(text="取消置顶" if self.topmost else "置顶")

    def _toggle_theme(self):
        """切换主题"""
        disable_auto_theme()
        toggle_theme()
        self.theme = get_theme()
        self._apply_theme()
        self._update_filter_buttons()
        self._update_auto_theme_button()
        self.refresh_list()
        self.status_label.config(text=f"已切换到{'深色' if self.theme.is_dark() else '浅色'}主题")

    def _toggle_auto_theme(self):
        """切换自动主题模式"""
        toggle_auto_theme()
        self._update_auto_theme_button()
        if is_auto_theme_enabled():
            # 立即应用一次自动主题
            apply_auto_theme()
            self.theme = get_theme()
            self._apply_theme()
            self._update_filter_buttons()
            self.refresh_list()
            self.status_label.config(text=f"已启用自动主题模式，当前为{'深色' if self.theme.is_dark() else '浅色'}主题")
        else:
            self.status_label.config(text="已关闭自动主题模式")

    def _update_auto_theme_button(self):
        """更新自动主题按钮文本"""
        enabled = is_auto_theme_enabled()
        colors = self.theme.colors
        text = "自动主题: 开" if enabled else "自动主题: 关"
        if enabled:
            self.auto_theme_btn.config(text=text, bg=colors["accent"], fg="white")
        else:
            self.auto_theme_btn.config(text=text, bg=colors["bg_tertiary"], fg=colors["fg_primary"])

    def _check_auto_theme(self):
        """检查是否需要自动切换主题"""
        try:
            if is_auto_theme_enabled():
                target_theme = get_theme_by_time()
                current_theme = "dark" if self.theme.is_dark() else "light"
                if target_theme != current_theme:
                    apply_auto_theme()
                    self.theme = get_theme()
                    self._apply_theme()
                    self._update_filter_buttons()
                    self._update_auto_theme_button()
                    self.refresh_list()
                    self.status_label.config(text=f"自动切换到{'深色' if self.theme.is_dark() else '浅色'}主题")
        except Exception as e:
            print(f"自动主题检查出错: {e}")
        # 每分钟检查一次
        self.root.after(60000, self._check_auto_theme)

    def _check_due_reminders(self):
        """检查到期提醒"""
        try:
            overdue = self.todo_manager.get_overdue()
            due_today = self.todo_manager.get_due_today()
            
            # 只提醒未完成的
            overdue_incomplete = [t for t in overdue if not t.completed]
            due_today_incomplete = [t for t in due_today if not t.completed]
            
            if overdue_incomplete:
                titles = ", ".join([t.title for t in overdue_incomplete[:3]])
                if len(overdue_incomplete) > 3:
                    titles += f" 等 {len(overdue_incomplete)} 项"
                messagebox.showwarning("逾期提醒", f"以下待办已逾期:\n{titles}", parent=self.root)
            
            if due_today_incomplete:
                titles = ", ".join([t.title for t in due_today_incomplete[:3]])
                if len(due_today_incomplete) > 3:
                    titles += f" 等 {len(due_today_incomplete)} 项"
                messagebox.showinfo("到期提醒", f"以下待办今天到期:\n{titles}", parent=self.root)
        except Exception as e:
            print(f"提醒检查出错: {e}")
        
        # 每小时检查一次
        self.root.after(3600000, self._check_due_reminders)

    def _on_frame_configure(self, event=None):
        """框架配置改变"""
        self.canvas.config(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        """Canvas配置改变"""
        self.canvas.itemconfig(self.canvas_window, width=event.width)

    def _on_mousewheel(self, event):
        """鼠标滚轮滚动"""
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _show_about(self):
        """显示关于对话框"""
        messagebox.showinfo("关于", "待办管理器 v1.0\n\n基于 Python + Tkinter 开发")

    def load_data(self):
        """加载数据"""
        data = self.storage.load()
        self.todo_manager = TodoManager.from_list(data)

    def save_data(self):
        """保存数据"""
        data = self.todo_manager.to_list()
        self.storage.save(data)

    def _on_close(self):
        """关闭窗口"""
        self.save_data()
        self.root.destroy()

    def run(self):
        """运行应用"""
        self.root.mainloop()
