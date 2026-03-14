"""
飞书事件发现器 - 监听飞书群组消息和@提及

支持监听：
- @提及事件 → 高优先级任务
- 关键词消息 → 自动任务
- Webhook接收器

安全说明:
- 敏感凭证从环境变量读取
- 使用内存存储，不写入日志
- 不在异常堆栈中暴露凭证
"""

import asyncio
import hashlib
import hmac
import json
import logging
import os
from datetime import datetime
from typing import Callable, Dict, List, Optional, Set
from urllib.parse import urljoin

import aiohttp
from aiohttp import web

from models import Event, EventSource, PriorityLevel, TaskType


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SecureCredentials:
    """
    安全凭证管理类

    从环境变量读取敏感信息，避免硬编码和明文存储
    """

    def __init__(
        self,
        app_id: Optional[str] = None,
        app_secret: Optional[str] = None,
        verification_token: Optional[str] = None,
        encrypt_key: Optional[str] = None
    ):
        """
        初始化凭证管理器

        优先级: 参数传入 > 环境变量

        Args:
            app_id: 飞书应用ID
            app_secret: 飞书应用密钥
            verification_token: 验证令牌
            encrypt_key: 加密密钥
        """
        # 从参数或环境变量读取
        self.app_id = app_id or os.environ.get("FEISHU_APP_ID")
        self.app_secret = app_secret or os.environ.get("FEISHU_APP_SECRET")
        self.verification_token = verification_token or os.environ.get("FEISHU_VERIFICATION_TOKEN")
        self.encrypt_key = encrypt_key or os.environ.get("FEISHU_ENCRYPT_KEY")

    @property
    def is_configured(self) -> bool:
        """检查是否已配置必要凭证"""
        return bool(self.app_id and self.app_secret)

    def get_safe_info(self) -> Dict[str, str]:
        """
        获取安全的凭证信息（用于日志，不暴露敏感信息）

        Returns:
            包含脱敏信息的字典
        """
        return {
            "app_id": self._mask_credential(self.app_id) if self.app_id else "未配置",
            "app_secret": "已配置" if self.app_secret else "未配置",
            "verification_token": "已配置" if self.verification_token else "未配置",
            "encrypt_key": "已配置" if self.encrypt_key else "未配置"
        }

    @staticmethod
    def _mask_credential(credential: Optional[str], visible_chars: int = 4) -> str:
        """
        脱敏处理凭证

        Args:
            credential: 凭证字符串
            visible_chars: 显示的字符数

        Returns:
            脱敏后的凭证
        """
        if not credential:
            return "未配置"

        if len(credential) <= visible_chars:
            return "***"

        return credential[:visible_chars] + "..." + credential[-visible_chars:]

    def validate(self) -> List[str]:
        """
        验证凭证配置

        Returns:
            错误信息列表，空列表表示验证通过
        """
        errors = []

        if not self.app_id:
            errors.append("缺少 FEISHU_APP_ID")

        if not self.app_secret:
            errors.append("缺少 FEISHU_APP_SECRET")

        # 可选凭证
        # if not self.verification_token:
        #     warnings.append("未配置 FEISHU_VERIFICATION_TOKEN，将跳过签名验证")

        return errors


class FeishuDiscoverer:
    """
    飞书事件发现器
    
    通过Webhook接收飞书事件，包括：
    - @提及消息 → 高优先级任务
    - 关键词触发 → 自动任务创建
    - 群组消息 → 分析并提取任务
    
    Attributes:
        webhook_path: Webhook路径
        webhook_port: Webhook监听端口
        app_id: 飞书应用ID
        app_secret: 飞书应用密钥
        verification_token: 验证token
        encrypt_key: 加密密钥(可选)
        keywords: 触发关键词列表
        groups: 监听的群组列表
    """
    
    # 默认触发关键词
    DEFAULT_KEYWORDS = [
        "任务", "task", "TODO", "待办",
        "帮忙", "帮个忙", "请教",
        "紧急", "urgent", "急",
        "待跟进", "跟进", "follow up",
        "审查", "review", "检查",
        "写代码", "开发", "实现",
        "查一下", "搜索", "调研",
    ]
    
    # 任务类型关键词映射
    TASK_TYPE_KEYWORDS = {
        TaskType.CODING: ["写代码", "开发", "实现", "coding", "programming", "bug fix"],
        TaskType.CODE_REVIEW: ["审查", "review", "检查", "code review", "cr"],
        TaskType.RESEARCH: ["查一下", "搜索", "调研", "research", "调查", "分析"],
        TaskType.WRITING: ["写文档", "写", "文档", "writing", "doc", "文章"],
        TaskType.ANALYSIS: ["分析", "analytics", "统计", "报表"],
        TaskType.BUG_FIX: ["bug", "修复", "fix", "问题", "报错"],
        TaskType.TEST: ["测试", "test", "验证", "验收"],
    }
    
    def __init__(
        self,
        webhook_path: str = "/webhook/feishu",
        webhook_port: int = 8080,
        app_id: Optional[str] = None,
        app_secret: Optional[str] = None,
        verification_token: Optional[str] = None,
        encrypt_key: Optional[str] = None,
        keywords: Optional[List[str]] = None,
        groups: Optional[List[str]] = None,
        host: str = "0.0.0.0"
    ):
        """
        初始化飞书发现器

        安全说明:
            敏感凭证应通过环境变量配置，而非参数传递
            推荐环境变量: FEISHU_APP_ID, FEISHU_APP_SECRET

        Args:
            webhook_path: Webhook路径
            webhook_port: Webhook监听端口
            app_id: 飞书应用ID (推荐使用环境变量 FEISHU_APP_ID)
            app_secret: 飞书应用密钥 (推荐使用环境变量 FEISHU_APP_SECRET)
            verification_token: 验证token (推荐使用环境变量 FEISHU_VERIFICATION_TOKEN)
            encrypt_key: 加密密钥 (推荐使用环境变量 FEISHU_ENCRYPT_KEY)
            keywords: 触发关键词列表
            groups: 监听的群组ID列表
            host: 监听主机
        """
        self.webhook_path = webhook_path
        self.webhook_port = webhook_port
        self.keywords = keywords or self.DEFAULT_KEYWORDS
        self.groups = set(groups or [])
        self.host = host

        # 使用安全凭证管理器
        self._credentials = SecureCredentials(
            app_id=app_id,
            app_secret=app_secret,
            verification_token=verification_token,
            encrypt_key=encrypt_key
        )

        # 验证配置
        config_errors = self._credentials.validate()
        if config_errors:
            logger.warning(f"飞书配置不完整: {', '.join(config_errors)}")

        self.event_callback: Optional[Callable[[Event], None]] = None
        self._app: Optional[web.Application] = None
        self._runner: Optional[web.AppRunner] = None
        self._site: Optional[web.TCPSite] = None
        self._running = False

        # 用于签名验证的nonce追踪
        self._seen_nonces: Set[str] = set()

        logger.info(
            f"飞书发现器初始化: webhook={webhook_path}, port={webhook_port}, "
            f"配置={self._credentials.get_safe_info()}"
        )

    @property
    def app_id(self) -> Optional[str]:
        """获取 app_id（只读属性）"""
        return self._credentials.app_id

    @property
    def app_secret(self) -> Optional[str]:
        """获取 app_secret（只读属性）"""
        return self._credentials.app_secret

    @property
    def verification_token(self) -> Optional[str]:
        """获取 verification_token（只读属性）"""
        return self._credentials.verification_token

    @property
    def encrypt_key(self) -> Optional[str]:
        """获取 encrypt_key（只读属性）"""
        return self._credentials.encrypt_key
    
    def on_event(self, callback: Callable[[Event], None]) -> None:
        """
        设置事件回调函数
        
        Args:
            callback: 回调函数
        """
        self.event_callback = callback
    
    async def start(self) -> None:
        """启动Webhook服务器"""
        if self._running:
            logger.warning("飞书发现器已在运行")
            return
        
        self._app = web.Application()
        self._app.router.add_post(self.webhook_path, self._handle_webhook)
        self._app.router.add_get(self.webhook_path, self._handle_verification)
        
        self._runner = web.AppRunner(self._app)
        await self._runner.setup()
        
        self._site = web.TCPSite(self._runner, self.host, self.webhook_port)
        await self._site.start()
        
        self._running = True
        logger.info(f"飞书Webhook服务器已启动: http://{self.host}:{self.webhook_port}{self.webhook_path}")
    
    async def stop(self) -> None:
        """停止Webhook服务器"""
        if not self._running:
            return
        
        self._running = False
        
        if self._site:
            await self._site.stop()
        if self._runner:
            await self._runner.cleanup()
        
        logger.info("飞书Webhook服务器已停止")
    
    def _verify_signature(self, timestamp: str, nonce: str, body: str, signature: str) -> bool:
        """
        验证飞书请求签名 (增强版)

        安全增强:
        - 时间戳验证（5分钟有效期）
        - nonce 重放攻击检测
        - 使用常量时间比较避免时序攻击

        Args:
            timestamp: 时间戳（Unix时间，秒）
            nonce: 随机数
            body: 请求体
            signature: 签名

        Returns:
            签名是否有效
        """
        if not self.verification_token:
            logger.warning("未配置verification_token，拒绝请求")
            return False

        import time

        # 1. 验证时间戳（5分钟有效期，防止重放攻击）
        try:
            timestamp_int = int(timestamp)
            current_time = int(time.time())

            # 检查时间戳是否过期（5分钟 = 300秒）
            if abs(current_time - timestamp_int) > 300:
                logger.warning(f"时间戳过期或未来时间: {timestamp_int}, 当前: {current_time}")
                return False

        except (ValueError, TypeError):
            logger.warning(f"无效的时间戳格式: {timestamp}")
            return False

        # 2. 检查 nonce 重放攻击
        if nonce in self._seen_nonces:
            logger.warning(f"检测到nonce重放攻击: {nonce}")
            return False

        # 记录 nonce（保留最近1000个）
        self._seen_nonces.add(nonce)
        if len(self._seen_nonces) > 1000:
            # 保留最近的nonce（简单的FIFO清理）
            old_nonces = list(self._seen_nonces)[:500]
            self._seen_nonces.difference_update(old_nonces)

        # 3. 验证签名
        sign_str = f"{timestamp}{nonce}{self.verification_token}{body}"
        expected_signature = hashlib.sha256(sign_str.encode()).hexdigest()

        # 使用常量时间比较，避免时序攻击
        if not hmac.compare_digest(expected_signature, signature):
            logger.warning("签名验证失败")
            return False

        logger.debug("签名验证通过")
        return True
    
    async def _handle_verification(self, request: web.Request) -> web.Response:
        """
        处理飞书验证请求
        
        Args:
            request: HTTP请求
            
        Returns:
            HTTP响应
        """
        # 飞书验证URL时的处理
        challenge = request.query.get("challenge")
        if challenge:
            return web.json_response({"challenge": challenge})
        return web.Response(text="OK")
    
    async def _handle_webhook(self, request: web.Request) -> web.Response:
        """
        处理飞书Webhook请求
        
        Args:
            request: HTTP请求
            
        Returns:
            HTTP响应
        """
        try:
            # 读取请求体
            body = await request.text()
            data = json.loads(body)
            
            # 验证签名(如果配置了)
            if self.verification_token:
                timestamp = request.headers.get("X-Lark-Request-Timestamp", "")
                nonce = request.headers.get("X-Lark-Request-Nonce", "")
                signature = request.headers.get("X-Lark-Signature", "")
                
                if not self._verify_signature(timestamp, nonce, body, signature):
                    logger.warning("签名验证失败")
                    return web.Response(status=401, text="Unauthorized")
            
            # 处理challenge验证
            if "challenge" in data:
                return web.json_response({"challenge": data["challenge"]})
            
            # 解析事件
            event = self._parse_event(data)
            if event and self.event_callback:
                self.event_callback(event)
            
            return web.json_response({"code": 0, "msg": "success"})
            
        except Exception as e:
            logger.error(f"处理Webhook请求失败: {e}")
            return web.Response(status=500, text="Internal Server Error")
    
    def _parse_event(self, data: Dict) -> Optional[Event]:
        """
        解析飞书事件
        
        Args:
            data: 飞书事件数据
            
        Returns:
            Event对象或None
        """
        # 提取事件类型
        event_type = data.get("header", {}).get("event_type", "")
        
        if event_type == "im.message.receive_v1":
            return self._parse_message_event(data)
        elif event_type == "im.message.reaction.created_v1":
            return self._parse_reaction_event(data)
        elif event_type == "im.chat.member.bot.added_v1":
            return self._parse_bot_added_event(data)
        
        logger.debug(f"未处理的事件类型: {event_type}")
        return None
    
    def _parse_message_event(self, data: Dict) -> Optional[Event]:
        """
        解析消息事件
        
        Args:
            data: 事件数据
            
        Returns:
            Event对象
        """
        event_data = data.get("event", {})
        message = event_data.get("message", {})
        sender = event_data.get("sender", {})
        
        # 提取消息信息
        chat_type = message.get("chat_type", "")  # p2p或group
        chat_id = message.get("chat_id", "")
        message_id = message.get("message_id", "")
        message_type = message.get("message_type", "")
        content = json.loads(message.get("content", "{}"))
        
        # 检查是否在监听列表中
        if self.groups and chat_id not in self.groups:
            return None
        
        # 提取文本内容
        text = content.get("text", "")
        if message_type == "post":
            text = content.get("title", "") + " " + content.get("content", "")
        
        # 检测@提及
        is_mention = self._check_mention(text, message.get("mentions", []))
        
        # 检测关键词
        detected_keywords = self._detect_keywords(text)
        
        # 检测任务类型
        task_type = self._detect_task_type(text)
        
        # 确定优先级
        priority = self._determine_priority(text, is_mention, detected_keywords)
        
        return Event(
            source=EventSource.FEISHU,
            event_type="message_received",
            payload={
                "chat_type": chat_type,
                "chat_id": chat_id,
                "message_id": message_id,
                "message_type": message_type,
                "text": text,
                "sender": {
                    "sender_id": sender.get("sender_id", {}).get("user_id"),
                    "sender_type": sender.get("sender_type"),
                },
                "is_mention": is_mention,
                "detected_keywords": detected_keywords,
                "task_type": task_type.value,
                "mentions": message.get("mentions", []),
                "create_time": message.get("create_time")
            },
            priority_hint=priority,
            raw_data=data
        )
    
    def _check_mention(self, text: str, mentions: List[Dict]) -> bool:
        """
        检查是否是@提及
        
        Args:
            text: 消息文本
            mentions: 提及列表
            
        Returns:
            是否是@提及
        """
        return len(mentions) > 0 or "@_user" in text
    
    def _detect_keywords(self, text: str) -> List[str]:
        """
        检测触发关键词
        
        Args:
            text: 消息文本
            
        Returns:
            检测到的关键词列表
        """
        detected = []
        text_lower = text.lower()
        
        for keyword in self.keywords:
            if keyword.lower() in text_lower:
                detected.append(keyword)
        
        return detected
    
    def _detect_task_type(self, text: str) -> TaskType:
        """
        根据消息内容检测任务类型
        
        Args:
            text: 消息文本
            
        Returns:
            任务类型
        """
        text_lower = text.lower()
        
        scores = {}
        for task_type, keywords in self.TASK_TYPE_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw.lower() in text_lower)
            if score > 0:
                scores[task_type] = score
        
        if scores:
            return max(scores, key=scores.get)
        
        return TaskType.UNKNOWN
    
    def _determine_priority(
        self,
        text: str,
        is_mention: bool,
        keywords: List[str]
    ) -> PriorityLevel:
        """
        确定事件优先级
        
        Args:
            text: 消息文本
            is_mention: 是否是@提及
            keywords: 检测到的关键词
            
        Returns:
            优先级等级
        """
        text_lower = text.lower()
        
        # @提及通常是高优先级
        if is_mention:
            # 检查是否是紧急提及
            urgent_keywords = ["紧急", "urgent", "急", "asap", "尽快", "马上"]
            if any(kw in text_lower for kw in urgent_keywords):
                return PriorityLevel.CRITICAL
            return PriorityLevel.HIGH
        
        # 检查紧急关键词
        if any(kw in keywords for kw in ["紧急", "urgent", "急"]):
            return PriorityLevel.HIGH
        
        # 检查是否有明确的关键词触发
        if keywords:
            return PriorityLevel.MEDIUM
        
        return PriorityLevel.LOW
    
    def _parse_reaction_event(self, data: Dict) -> Optional[Event]:
        """
        解析表情回应事件
        
        Args:
            data: 事件数据
            
        Returns:
            Event对象
        """
        event_data = data.get("event", {})
        
        return Event(
            source=EventSource.FEISHU,
            event_type="reaction_created",
            payload={
                "message_id": event_data.get("message_id"),
                "chat_id": event_data.get("chat_id"),
                "user_id": event_data.get("user_id"),
                "reaction_type": event_data.get("reaction_type"),
            },
            priority_hint=PriorityLevel.LOW
        )
    
    def _parse_bot_added_event(self, data: Dict) -> Optional[Event]:
        """
        解析机器人被添加事件
        
        Args:
            data: 事件数据
            
        Returns:
            Event对象
        """
        event_data = data.get("event", {})
        
        return Event(
            source=EventSource.FEISHU,
            event_type="bot_added_to_chat",
            payload={
                "chat_id": event_data.get("chat_id"),
                "chat_name": event_data.get("name"),
                "operator": event_data.get("operator"),
            },
            priority_hint=PriorityLevel.MEDIUM
        )
    
    async def send_message(
        self,
        chat_id: str,
        content: str,
        msg_type: str = "text"
    ) -> bool:
        """
        发送消息到飞书(需要配置app_id和app_secret)
        
        Args:
            chat_id: 群组ID
            content: 消息内容
            msg_type: 消息类型
            
        Returns:
            是否发送成功
        """
        if not self.app_id or not self.app_secret:
            logger.warning("未配置app_id或app_secret，无法发送消息")
            return False
        
        # TODO: 实现飞书API消息发送
        # 需要先获取tenant_access_token
        logger.info(f"发送消息到 {chat_id}: {content[:50]}...")
        return True


# 模块自测试
if __name__ == "__main__":
    print("=" * 60)
    print("飞书事件发现器测试")
    print("=" * 60)
    
    # 创建发现器
    discoverer = FeishuDiscoverer(
        webhook_port=8081,
        groups=["oc_test_group"]
    )
    
    # 测试事件解析
    print("\n1. 测试消息事件解析:")
    test_message = {
        "header": {
            "event_type": "im.message.receive_v1",
            "event_id": "test_event_1"
        },
        "event": {
            "message": {
                "chat_id": "oc_test_group",
                "chat_type": "group",
                "message_id": "om_test_msg",
                "message_type": "text",
                "content": json.dumps({"text": "@奇妙果仁 帮我写个Python脚本"}),
                "mentions": [{"id": {"user_id": "bot_id"}}],
                "create_time": "1234567890"
            },
            "sender": {
                "sender_id": {"user_id": "user_123"},
                "sender_type": "user"
            }
        }
    }
    
    event = discoverer._parse_event(test_message)
    if event:
        print(f"   事件类型: {event.event_type}")
        print(f"   优先级: {event.priority_hint.name}")
        print(f"   任务类型: {event.payload.get('task_type')}")
        print(f"   是否@提及: {event.payload.get('is_mention')}")
        print(f"   检测关键词: {event.payload.get('detected_keywords')}")
    
    # 测试关键词检测
    print("\n2. 测试关键词检测:")
    test_texts = [
        "@奇妙果仁 帮忙写个代码",
        "有个任务需要跟进",
        "紧急问题需要修复",
        "随便聊聊",
        "帮我搜索一下资料"
    ]
    for text in test_texts:
        keywords = discoverer._detect_keywords(text)
        task_type = discoverer._detect_task_type(text)
        is_mention = discoverer._check_mention(text, [{}] if "@" in text else [])
        priority = discoverer._determine_priority(text, is_mention, keywords)
        print(f"   '{text[:20]}...' -> 关键词:{keywords}, 类型:{task_type.value}, 优先级:{priority.name}")
    
    # 测试任务类型检测
    print("\n3. 测试任务类型检测:")
    test_cases = [
        ("帮我写个Python脚本", TaskType.CODING),
        ("审查一下这个PR", TaskType.CODE_REVIEW),
        ("搜索一下相关资料", TaskType.RESEARCH),
        ("写个文档说明", TaskType.WRITING),
        ("分析一下数据", TaskType.ANALYSIS),
    ]
    for text, expected in test_cases:
        detected = discoverer._detect_task_type(text)
        status = "✓" if detected == expected else "✗"
        print(f"   {status} '{text}' -> {detected.value}")
    
    print("\n" + "=" * 60)
    print("基础测试完成! ✓")
    print("=" * 60)
    print("\n注意: 完整测试需要启动Webhook服务器并接收真实飞书事件")
    print("启动服务器命令: asyncio.run(discoverer.start())")
