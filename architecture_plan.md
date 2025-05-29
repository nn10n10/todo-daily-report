# 软件架构与重构方案

## 方案概述

本方案旨在将现有项目重构为一个基于 PyQt5 的 MVC 架构，并集成 SQLAlchemy 进行数据持久化。目标是提高代码的可维护性、可扩展性、可测试性和整体代码质量。

## 1. 项目目录结构推荐

建议采用以下目录结构，以清晰地分离不同功能的代码：

```
project_root/
├── app/
│   ├── __init__.py
│   ├── main.py                   # 应用主入口，初始化 QApplication 和主窗口
│   ├── core/                     # 核心业务逻辑和服务
│   │   ├── __init__.py
│   │   └── services/             # 例如：TaskService, ReminderService (如果需要)
│   │       ├── __init__.py
│   │       └── task_service.py
│   ├── models/                   # SQLAlchemy 数据模型
│   │   ├── __init__.py
│   │   ├── base.py               # SQLAlchemy Base 和引擎配置
│   │   └── task.py               # Task 模型 (包含评论等关联关系)
│   │   └── comment.py            # Comment 模型 (如果独立定义)
│   │   └── project.py            # Project 模型 (如果需要独立管理项目)
│   ├── views/                    # PyQt5 视图组件 (UI 窗口和对话框)
│   │   ├── __init__.py
│   │   ├── main_window.py        # 主窗口 UI
│   │   ├── task_list_view.py     # 任务列表视图 (QTableWidget 或类似)
│   │   ├── task_detail_view.py   # 任务详情视图
│   │   └── dialogs/              # 对话框 UI
│   │       ├── __init__.py
│   │       ├── task_dialog.py
│   │       └── reminder_dialog.py
│   │       └── settings_dialog.py
│   ├── controllers/              # PyQt5 控制器 (连接视图和模型/服务)
│   │   ├── __init__.py
│   │   ├── main_controller.py    # 主窗口控制器
│   │   └── task_controller.py    # 任务相关操作的控制器
│   └── utils/                    # 通用工具函数
│       ├── __init__.py
│       └── helpers.py
├── config/                       # 配置文件
│   ├── __init__.py
│   ├── settings.py               # 应用配置 (例如数据库连接字符串)
│   └── custom_templates.json     # (保留现有)
│   └── report_templates.py       # (保留现有)
├── database/                     # 数据库迁移脚本和种子数据 (如果使用 Alembic)
│   └── alembic/                  # Alembic 迁移环境
├── logs/                         # 日志文件目录
├── tests/                        # 测试代码
│   ├── __init__.py
│   ├── unit/
│   └── integration/
├── .gitignore
├── requirements.txt
└── README.md
```

## 2. MVC 各组件职责定义

*   **Model (模型)**:
    *   **职责**:
        *   定义数据结构和业务实体 (例如：`Task`, `Comment`, `Project`)。
        *   使用 SQLAlchemy ORM 进行数据持久化，封装数据库交互逻辑。
        *   包含数据的验证逻辑和业务规则。
        *   不直接与视图交互，也不包含 UI 逻辑。
    *   **实现**:
        *   在 `app/models/` 目录下创建 SQLAlchemy 模型类。
        *   例如，`app/models/task.py` 将定义 `Task` 表结构及其与其他模型的关系。
        *   `app/models/base.py` 将包含 SQLAlchemy 的 `declarative_base()` 和数据库引擎/会话的创建逻辑。

*   **View (视图)**:
    *   **职责**:
        *   负责用户界面的展示和布局。
        *   接收用户输入。
        *   将数据显示给用户。
        *   不包含业务逻辑或直接的数据操作。
        *   通过信号 (signals) 将用户操作通知给控制器。
    *   **实现**:
        *   在 `app/views/` 目录下创建 PyQt5 窗口和控件类。
        *   例如，`app/views/main_window.py` 定义主窗口的 UI 结构。
        *   `app/views/task_list_view.py` 负责展示任务列表。
        *   视图应尽可能“被动”，仅负责展示和触发事件。

*   **Controller (控制器)**:
    *   **职责**:
        *   作为模型和视图之间的协调者。
        *   接收视图发出的用户操作信号 (slots)。
        *   调用模型/服务来处理业务逻辑和数据操作。
        *   根据模型/服务的返回结果更新视图。
        *   管理应用程序的流程和状态。
    *   **实现**:
        *   在 `app/controllers/` 目录下创建控制器类。
        *   例如，`app/controllers/task_controller.py` 将包含处理添加、编辑、删除任务等操作的方法。
        *   控制器会持有对其管理的视图和所需模型/服务的引用。

## 3. SQLAlchemy 集成方案

*   **初始化**:
    *   在 `app/models/base.py` 中：
        *   定义 `Base = declarative_base()`。
        *   创建数据库引擎 (`engine = create_engine(DATABASE_URL)`)，`DATABASE_URL` 从 `config/settings.py` 读取。
        *   创建会话工厂 (`SessionFactory = sessionmaker(bind=engine)`)。
    *   在应用启动时 (例如 `app/main.py` 或主控制器中)，调用 `Base.metadata.create_all(engine)` 来创建所有定义的表（如果它们尚不存在）。对于更复杂的数据库迁移，推荐使用 Alembic。

*   **数据模型定义**:
    *   **`Task` 模型 (`app/models/task.py`)**:
        *   将现有 `models/task_model.py` 中的 `Task` 类改写为 SQLAlchemy 模型。
        *   字段将映射到数据库表的列，例如：
            ```python
            from sqlalchemy import Column, Integer, String, DateTime, Float, Boolean, ForeignKey, Text
            from sqlalchemy.orm import relationship
            from .base import Base
            from datetime import datetime

            class Task(Base):
                __tablename__ = 'tasks'

                id = Column(Integer, primary_key=True, index=True)
                title = Column(String, nullable=False)
                due_date = Column(DateTime)
                start_date = Column(DateTime)
                # ... 其他字段，参考现有 Task 类和 database_manager.py 中的表结构
                description = Column(Text)
                status = Column(String, default='未着手')
                project_name = Column(String, ForeignKey('projects.name')) # 假设有 Project 模型
                estimated_time = Column(Float, default=0.0)
                actual_time = Column(Float, default=0.0)
                actual_start_date = Column(DateTime)
                actual_end_date = Column(DateTime)
                creation_date = Column(DateTime, default=datetime.utcnow)
                source = Column(String, default='local')
                issue_key = Column(String, unique=True, index=True, nullable=True) # Backlog issue key
                backlog_project_id = Column(Integer, nullable=True)
                source_url = Column(String, nullable=True)
                reminder_enabled = Column(Boolean, default=True)
                reminder_days = Column(Integer, default=0) # 0 表示默认，具体天数或特殊值

                # 关系
                comments = relationship("Comment", backref="task", cascade="all, delete-orphan")
                project = relationship("Project", back_populates="tasks") # 假设 Project 模型有 tasks 关系

                @property
                def completed(self):
                    return self.status == '完了'

                @completed.setter
                def completed(self, value):
                    if value:
                        self.status = '完了'
                    elif self.status == '完了':
                        self.status = '未着手'
            ```
    *   **`Comment` 模型 (`app/models/comment.py`)**:
        *   用于存储任务的评论。
            ```python
            from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
            from sqlalchemy.orm import relationship
            from .base import Base
            from datetime import datetime

            class Comment(Base):
                __tablename__ = 'comments'

                id = Column(Integer, primary_key=True, index=True)
                task_id = Column(Integer, ForeignKey('tasks.id'), nullable=False)
                text = Column(Text, nullable=False)
                timestamp = Column(DateTime, default=datetime.utcnow)
            ```
    *   **`Project` 模型 (`app/models/project.py`)** (可选，但推荐用于更好的组织):
        *   用于管理项目。
            ```python
            from sqlalchemy import Column, Integer, String
            from sqlalchemy.orm import relationship
            from .base import Base

            class Project(Base):
                __tablename__ = 'projects'

                id = Column(Integer, primary_key=True, index=True)
                name = Column(String, unique=True, nullable=False, index=True)

                tasks = relationship("Task", back_populates="project")
            ```
    *   **通用实体**:
        *   **日志记录**: SQLAlchemy 本身不直接处理应用日志，但可以将日志信息（如果需要持久化到数据库）存储在专门的日志模型中。通常，文件日志更常见。
        *   **配置项**: 如果需要动态配置并存储在数据库中，可以创建一个 `Setting` 模型。否则，`config/settings.py` 或 JSON 文件可能更简单。

*   **数据库会话 (Session) 管理**:
    *   **策略**:
        *   **每个请求/操作一个会话 (Session-per-request/operation)**: 这是 Web 应用中常见的模式，对于桌面应用，可以理解为每个用户触发的完整操作（例如“添加任务”）使用一个会话。
        *   控制器方法开始时获取一个新的会话，操作完成后提交或回滚，并关闭会话。
    *   **实现**:
        *   在 `app/models/base.py` 中创建 `SessionFactory`。
        *   控制器或服务层方法可以使用 `with SessionFactory() as session:` 上下文管理器来确保会话正确关闭。
            ```python
            # 在控制器或服务中
            from app.models.base import SessionFactory

            def create_new_task(title, due_date):
                with SessionFactory() as session:
                    try:
                        new_task = Task(title=title, due_date=due_date)
                        session.add(new_task)
                        session.commit()
                        session.refresh(new_task) # 获取新生成的 ID 等信息
                        return new_task
                    except Exception as e:
                        session.rollback()
                        # 处理错误，记录日志
                        raise e
            ```

*   **CRUD 操作推荐实现模式**:
    *   **封装在服务层 (Service Layer)**: 在 `app/core/services/` 目录下创建服务类 (例如 `TaskService`) 来封装 CRUD 操作和相关业务逻辑。控制器调用这些服务方法。
    *   **`TaskService` 示例 (`app/core/services/task_service.py`)**:
        ```python
        from app.models.base import SessionFactory
        from app.models.task import Task, Comment # 假设 Comment 也在这里或被导入
        from app.models.project import Project # 假设有 Project 模型
        from sqlalchemy.orm import joinedload # 用于预加载关系数据，避免 N+1 问题
        from typing import List, Optional

        class TaskService:
            def get_task_by_id(self, task_id: int) -> Optional[Task]:
                with SessionFactory() as session:
                    return session.query(Task).options(joinedload(Task.comments)).get(task_id)

            def get_all_tasks(self) -> List[Task]:
                with SessionFactory() as session:
                    return session.query(Task).options(joinedload(Task.comments), joinedload(Task.project)).all()

            def create_task(self, data: dict) -> Task:
                with SessionFactory() as session:
                    # 可以在这里处理 project_name 到 project_id 的转换，或者创建新 Project
                    project_name = data.pop('project_name', None)
                    project = None
                    if project_name:
                        project = session.query(Project).filter_by(name=project_name).first()
                        if not project:
                            project = Project(name=project_name)
                            session.add(project)
                            # session.flush() # 如果需要立即获取 project.id

                    new_task = Task(**data, project=project)
                    session.add(new_task)
                    session.commit()
                    session.refresh(new_task)
                    return new_task

            def update_task(self, task_id: int, data: dict) -> Optional[Task]:
                with SessionFactory() as session:
                    task = session.query(Task).get(task_id)
                    if task:
                        project_name = data.pop('project_name', None)
                        if project_name:
                            project = session.query(Project).filter_by(name=project_name).first()
                            if not project:
                                project = Project(name=project_name)
                                session.add(project)
                            task.project = project

                        for key, value in data.items():
                            setattr(task, key, value)
                        session.commit()
                        session.refresh(task)
                        return task
                    return None

            def delete_task(self, task_id: int) -> bool:
                with SessionFactory() as session:
                    task = session.query(Task).get(task_id)
                    if task:
                        session.delete(task)
                        session.commit()
                        return True
                    return False

            # Comment 和 Project 的 CRUD 方法也可以类似地添加到 TaskService 或独立的 CommentService/ProjectService
        ```

## 4. 关键组件间通信机制

*   **视图 (View) 与 控制器 (Controller)**:
    *   **PyQt5 信号与槽 (Signals and Slots)**: 这是主要的通信方式。
        *   视图中的用户操作（如按钮点击、文本输入完成）会发出信号。
        *   控制器中的槽函数连接到这些信号，以响应用操作。
        *   控制器处理完逻辑后，可以直接调用视图的方法来更新显示内容，或者视图可以暴露一些槽函数供控制器调用以更新特定部分。
    *   **示例**:
        ```python
        # In View (e.g., app/views/task_dialog.py)
        class AddTaskDialog(QDialog):
            # 定义一个信号，当用户点击“保存”时发出，携带任务数据
            task_saved = pyqtSignal(dict)

            def __init__(self, parent=None):
                super().__init__(parent)
                # ... UI setup ...
                self.save_button.clicked.connect(self.on_save)

            def on_save(self):
                data = {
                    'title': self.title_edit.text(),
                    # ... 其他数据 ...
                }
                self.task_saved.emit(data)
                self.accept()

        # In Controller (e.g., app/controllers/task_controller.py)
        class TaskController:
            def __init__(self, main_view, task_service):
                self.main_view = main_view # 主窗口视图
                self.task_service = task_service
                # ... 连接主视图的信号 ...
                self.main_view.add_task_action.triggered.connect(self.show_add_task_dialog)

            def show_add_task_dialog(self):
                dialog = AddTaskDialog(self.main_view)
                dialog.task_saved.connect(self.handle_save_new_task) # 连接对话框的信号
                dialog.exec_()

            @pyqtSlot(dict) # 明确这是一个槽函数
            def handle_save_new_task(self, task_data):
                try:
                    new_task = self.task_service.create_task(task_data)
                    # 通知主视图更新任务列表
                    self.main_view.add_task_to_list_view(new_task) # 假设主视图有此方法
                except Exception as e:
                    # 显示错误消息给用户
                    QMessageBox.critical(self.main_view, "Error", f"Failed to save task: {e}")
        ```

*   **控制器 (Controller) 与 模型/服务 (Model/Service)**:
    *   控制器直接调用模型/服务层的方法来执行业务逻辑和数据操作。
    *   模型/服务层将结果（例如，获取的数据对象、操作成功/失败状态）返回给控制器。

*   **数据绑定 (Data Binding)**:
    *   虽然 PyQt5 没有像某些框架那样内置强大的声明式数据绑定，但可以通过以下方式实现类似效果：
        *   **手动更新**: 控制器在数据变化后显式调用视图的方法来更新 UI 元素。这是最直接的方式。
        *   **观察者模式**: 模型/服务可以实现观察者模式，当数据变化时通知已注册的观察者（通常是控制器或专门的视图更新器）。控制器再更新视图。
        *   **模型-视图代理 (QAbstractItemModel)**: 对于列表或表格数据 (如 `QTableView`, `QListView`)，可以创建自定义的 `QAbstractItemModel` 子类。这个模型直接与数据源（例如，通过服务层获取的任务列表）交互，并能有效地通知视图更新。当底层数据通过服务层改变时，可以触发模型的信号 (如 `dataChanged`, `rowsInserted`)，视图会自动刷新。这是处理集合数据的推荐方式。

## 5. 目标实现

*   **可维护性**:
    *   MVC 模式清晰分离了关注点，使得修改一个组件（如 UI）时，对其他组件（如业务逻辑）的影响降到最低。
    *   服务层封装了业务逻辑，使得逻辑更集中和易于理解。
*   **可扩展性**:
    *   添加新功能时，可以更容易地添加新的视图、控制器和模型/服务，而无需大规模修改现有代码。
    *   例如，添加一个新的实体类型，只需创建新的模型、相关的服务方法、视图和控制器。
*   **可测试性**:
    *   业务逻辑（在模型和服务层）和 UI 逻辑（在视图和控制器）分离，使得单元测试更容易。
    *   可以独立测试服务层的方法，模拟数据库交互。
    *   控制器逻辑也可以通过模拟视图和服务来进行测试。
*   **整体代码质量**:
    *   遵循设计模式和明确的职责划分，有助于减少代码冗余和复杂性。
    *   SQLAlchemy 提供了更高级和更安全的数据库交互方式，减少了直接编写 SQL 的错误。

## 迁移现有代码的建议步骤

1.  **设置新项目结构**: 创建上述推荐的目录结构。
2.  **配置 SQLAlchemy**:
    *   在 `app/models/base.py` 中设置 `Base`, `engine`, `SessionFactory`。
    *   在 `config/settings.py` 中定义数据库连接字符串。
3.  **定义核心模型**:
    *   从 `Task` 开始，在 `app/models/task.py` 中创建 SQLAlchemy 模型。
    *   根据需要创建 `Comment` 和 `Project` 模型。
4.  **创建服务层**:
    *   创建 `TaskService` (`app/core/services/task_service.py`)，并开始将 `database/database_manager.py` 中的数据操作逻辑迁移到服务方法中，使用 SQLAlchemy ORM。
5.  **重构 UI (视图)**:
    *   将现有 UI 代码 (例如 `task_manager.py` 中的 UI 部分, `ui/` 目录下的文件) 逐步迁移到 `app/views/` 目录下。
    *   目标是使视图类只负责 UI 的构建和展示，移除其中的业务逻辑和直接数据操作。
    *   定义清晰的信号供控制器连接。
6.  **创建控制器**:
    *   为主要视图创建控制器 (例如 `MainController`, `TaskController`)。
    *   将 `task_manager.py` 中与 UI 事件处理相关的逻辑迁移到控制器中。
    *   控制器将使用 `TaskService` 与数据交互，并更新视图。
7.  **连接各层**:
    *   在 `app/main.py` 中初始化应用、服务、主控制器和主视图，并将它们连接起来。
8.  **逐步替换**:
    *   可以先从一个小的功能模块开始重构，例如任务列表的显示。
    *   逐步将 `task_manager.py` 中的功能分解并迁移到新的 MVC 结构中。
9.  **测试**: 边重构边编写单元测试和集成测试，确保功能正确性。

## Mermaid 图示 (简化)

*   **组件关系图**:
    ```mermaid
    graph TD
        UserInterface["View (PyQt5 UI)"] -- User Actions (Signals) --> Controller["Controller (PyQt5 Logic)"]
        Controller -- Calls Methods --> Service["Service Layer"]
        Service -- Uses ORM --> Model["Model (SQLAlchemy)"]
        Model -- Interacts with --> Database["Database (SQLite)"]
        Controller -- Updates UI --> UserInterface
        Service -- Returns Data/Status --> Controller
    ```

*   **建议的目录结构 (高级别)**:
    ```mermaid
    graph LR
        ProjectRoot --- App
        App --- Core
        App --- Models
        App --- Views
        App --- Controllers
        App --- Utils
        ProjectRoot --- Config
        ProjectRoot --- Database_Migrations
        ProjectRoot --- Logs
        ProjectRoot --- Tests

        Core --- Services