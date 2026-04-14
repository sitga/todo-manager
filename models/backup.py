"""
数据自动备份模块
"""
import json
import os
from datetime import datetime


class BackupManager:
    """自动备份管理器"""

    def __init__(self, backup_dir=None, max_backups=10):
        if backup_dir is None:
            # 默认备份路径：用户目录下的 .todo_app/backups/
            home_dir = os.path.expanduser("~")
            backup_dir = os.path.join(home_dir, ".todo_app", "backups")

        self.backup_dir = backup_dir
        self.max_backups = max_backups
        self._ensure_directory()

    def _ensure_directory(self):
        """确保备份目录存在"""
        if not os.path.exists(self.backup_dir):
            os.makedirs(self.backup_dir, exist_ok=True)

    def create_backup(self, data):
        """
        创建备份文件

        Args:
            data: 要备份的数据（列表或字典）

        Returns:
            str: 备份文件路径，失败返回None
        """
        try:
            self._ensure_directory()

            # 生成带时间戳的文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"backup_{timestamp}.json"
            filepath = os.path.join(self.backup_dir, filename)

            # 写入备份文件
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            # 清理旧备份
            self._cleanup_old_backups()

            return filepath
        except (IOError, OSError, json.JSONEncodeError) as e:
            print(f"创建备份失败: {e}")
            return None

    def _cleanup_old_backups(self):
        """清理旧备份文件，只保留最近N份"""
        try:
            # 获取所有备份文件
            backups = []
            for filename in os.listdir(self.backup_dir):
                if filename.startswith("backup_") and filename.endswith(".json"):
                    filepath = os.path.join(self.backup_dir, filename)
                    try:
                        mtime = os.path.getmtime(filepath)
                        backups.append((filepath, mtime))
                    except OSError:
                        continue

            # 按修改时间排序（最新的在前）
            backups.sort(key=lambda x: x[1], reverse=True)

            # 删除超出保留数量的旧备份
            if len(backups) > self.max_backups:
                for filepath, _ in backups[self.max_backups:]:
                    try:
                        os.remove(filepath)
                    except OSError:
                        pass

        except OSError:
            pass

    def get_backup_list(self):
        """
        获取备份文件列表

        Returns:
            list: 备份文件信息列表，每项包含路径、文件名、创建时间
        """
        backups = []
        try:
            if not os.path.exists(self.backup_dir):
                return backups

            for filename in os.listdir(self.backup_dir):
                if filename.startswith("backup_") and filename.endswith(".json"):
                    filepath = os.path.join(self.backup_dir, filename)
                    try:
                        mtime = os.path.getmtime(filepath)
                        created_at = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
                        size = os.path.getsize(filepath)
                        backups.append({
                            "path": filepath,
                            "filename": filename,
                            "created_at": created_at,
                            "size": size
                        })
                    except OSError:
                        continue

            # 按创建时间排序（最新的在前）
            backups.sort(key=lambda x: x["created_at"], reverse=True)

        except OSError:
            pass

        return backups

    def restore_backup(self, backup_path):
        """
        从备份文件恢复数据

        Args:
            backup_path: 备份文件路径

        Returns:
            list/dict: 恢复的数据，失败返回None
        """
        try:
            if not os.path.exists(backup_path):
                return None

            with open(backup_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (IOError, OSError, json.JSONDecodeError) as e:
            print(f"恢复备份失败: {e}")
            return None

    def delete_backup(self, backup_path):
        """
        删除指定备份文件

        Args:
            backup_path: 备份文件路径

        Returns:
            bool: 是否成功删除
        """
        try:
            if os.path.exists(backup_path):
                os.remove(backup_path)
                return True
            return False
        except OSError:
            return False

    def clear_all_backups(self):
        """清空所有备份文件"""
        try:
            if not os.path.exists(self.backup_dir):
                return True

            for filename in os.listdir(self.backup_dir):
                if filename.startswith("backup_") and filename.endswith(".json"):
                    filepath = os.path.join(self.backup_dir, filename)
                    try:
                        os.remove(filepath)
                    except OSError:
                        pass
            return True
        except OSError:
            return False
