#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
群人格切换系统测试

测试方案: B+A+B
- B: 显示子Agent名称
- A: 奇妙果仁在子Agent群发消息启动任务（可见）
- B: 同时通知主群和子Agent群
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')

from group_message_handler import GroupPersonaManager, GroupMessageHandler, TaskForwarder


def test_group_config():
    """测试群组配置"""
    print("=" * 60)
    print("测试1: 群组配置加载")
    print("=" * 60)
    
    test_groups = [
        ("user:ou_9df633c624b84d8748c7f60d51ef793d", "奇妙果仁", "奇妙果仁"),
        ("oc_56863bc85611b749e32cda49860879e4", "蛛网", "🕸️ 蛛网"),
        ("oc_e16bed73d0ff895f78137df9586e14a8", "码匠", "⚡ 码匠"),
        ("oc_5d6a322644877afa3b1695846aca2b9b", "灵感", "💡 灵感"),
    ]
    
    all_passed = True
    for chat_id, expected_persona, expected_display in test_groups:
        config = GroupPersonaManager.get_group_config(chat_id)
        if config:
            passed = (config.persona == expected_persona and 
                     config.display_name == expected_display)
            status = "✅" if passed else "❌"
            print(f"{status} {chat_id[:20]}... -> {config.display_name}")
            if not passed:
                all_passed = False
        else:
            print(f"❌ {chat_id[:20]}... -> 配置未找到")
            all_passed = False
    
    return all_passed


def test_display_name():
    """测试Bot显示名称"""
    print("\n" + "=" * 60)
    print("测试2: Bot显示名称 (B - 显示子Agent名称)")
    print("=" * 60)
    
    test_cases = [
        ("user:ou_9df633c624b84d8748c7f60d51ef793d", "奇妙果仁"),
        ("oc_56863bc85611b749e32cda49860879e4", "🕸️ 蛛网"),
        ("oc_e16bed73d0ff895f78137df9586e14a8", "⚡ 码匠"),
        ("oc_5d6a322644877afa3b1695846aca2b9b", "💡 灵感"),
    ]
    
    all_passed = True
    for chat_id, expected in test_cases:
        result = GroupPersonaManager.get_display_name(chat_id)
        passed = result == expected
        status = "✅" if passed else "❌"
        print(f"{status} {chat_id[:20]}... -> {result}")
        if not passed:
            print(f"   期望: {expected}")
            all_passed = False
    
    return all_passed


def test_persona_detection():
    """测试人格检测"""
    print("\n" + "=" * 60)
    print("测试3: 人格与Emoji检测")
    print("=" * 60)
    
    test_cases = [
        ("oc_56863bc85611b749e32cda49860879e4", "蛛网", "🕸️"),
        ("oc_e16bed73d0ff895f78137df9586e14a8", "码匠", "⚡"),
        ("oc_5d6a322644877afa3b1695846aca2b9b", "灵感", "💡"),
    ]
    
    all_passed = True
    for chat_id, expected_persona, expected_emoji in test_cases:
        persona = GroupPersonaManager.get_persona(chat_id)
        emoji = GroupPersonaManager.get_emoji(chat_id)
        
        passed = (persona == expected_persona and emoji == expected_emoji)
        status = "✅" if passed else "❌"
        print(f"{status} {chat_id[:20]}... -> {persona} {emoji}")
        if not passed:
            print(f"   期望: {expected_persona} {expected_emoji}")
            all_passed = False
    
    return all_passed


def test_group_type_detection():
    """测试群组类型检测"""
    print("\n" + "=" * 60)
    print("测试4: 群组类型检测")
    print("=" * 60)
    
    test_cases = [
        ("user:ou_9df633c624b84d8748c7f60d51ef793d", True, False, "主群"),
        ("oc_56863bc85611b749e32cda49860879e4", False, True, "子Agent群"),
        ("oc_e16bed73d0ff895f78137df9586e14a8", False, True, "子Agent群"),
        ("oc_5d6a322644877afa3b1695846aca2b9b", False, True, "子Agent群"),
        ("unknown_group", False, False, "未知群"),
    ]
    
    all_passed = True
    for chat_id, is_main, is_subagent, description in test_cases:
        result_main = GroupPersonaManager.is_main_group(chat_id)
        result_sub = GroupPersonaManager.is_subagent_group(chat_id)
        
        passed = (result_main == is_main and result_sub == is_subagent)
        status = "✅" if passed else "❌"
        print(f"{status} {description}: 主群={result_main}, 子Agent群={result_sub}")
        if not passed:
            all_passed = False
    
    return all_passed


def test_task_routing():
    """测试任务路由"""
    print("\n" + "=" * 60)
    print("测试5: 任务类型到群组的映射")
    print("=" * 60)
    
    test_cases = [
        ("web_fetch", "oc_56863bc85611b749e32cda49860879e4", "🕸️ 蛛网"),
        ("video_analysis", "oc_56863bc85611b749e32cda49860879e4", "🕸️ 蛛网"),
        ("code_script", "oc_e16bed73d0ff895f78137df9586e14a8", "⚡ 码匠"),
        ("bug_fix", "oc_e16bed73d0ff895f78137df9586e14a8", "⚡ 码匠"),
        ("competitor_research", "oc_5d6a322644877afa3b1695846aca2b9b", "💡 灵感"),
    ]
    
    all_passed = True
    for task_type, expected_group, expected_name in test_cases:
        result = GroupPersonaManager.get_target_group_for_task(task_type)
        passed = result == expected_group
        status = "✅" if passed else "❌"
        print(f"{status} {task_type} -> {expected_name}")
        if not passed:
            print(f"   期望: {expected_group}")
            all_passed = False
    
    return all_passed


def test_forward_message():
    """测试转发消息生成 (A - 可见转发)"""
    print("\n" + "=" * 60)
    print("测试6: 转发消息生成 (A - 可见转发)")
    print("=" * 60)
    
    forwarder = TaskForwarder()
    
    msg = forwarder.create_forward_message(
        original_message="分析这个视频 https://example.com/video",
        sender="彤哥",
        task_type="video_analysis",
        target_group="oc_56863bc85611b749e32cda49860879e4"
    )
    
    # 检查关键元素
    checks = [
        ("📋" in msg, "包含任务图标"),
        ("彤哥" in msg, "包含发送者"),
        ("video_analysis" in msg, "包含任务类型"),
        ("🕸️ 蛛网" in msg, "包含目标群组"),
        ("https://example.com/video" in msg, "包含原始消息"),
    ]
    
    all_passed = True
    for passed, description in checks:
        status = "✅" if passed else "❌"
        print(f"{status} {description}")
        if not passed:
            all_passed = False
    
    print("\n转发消息预览:")
    print("-" * 40)
    print(msg[:300] + "...")
    print("-" * 40)
    
    return all_passed


def test_completion_notification():
    """测试完成通知 (B - 双通知)"""
    print("\n" + "=" * 60)
    print("测试7: 任务完成双通知 (B - 双通知)")
    print("=" * 60)
    
    forwarder = TaskForwarder()
    
    notifications = forwarder.create_completion_notification(
        task_id="batch_001",
        task_type="batch_fetch",
        source_group="oc_56863bc85611b749e32cda49860879e4",
        result_summary="成功抓取3个网页内容"
    )
    
    # 检查主群通知
    main_msg = notifications["main_group"]
    main_checks = [
        ("✅" in main_msg, "主群通知包含完成图标"),
        ("batch_001" in main_msg, "主群通知包含任务ID"),
        ("🧠⚡ 奇妙果仁" in main_msg, "主群通知包含奇妙果仁签名"),
    ]
    
    # 检查子Agent群通知
    sub_msg = notifications["subagent_group"]
    sub_checks = [
        ("✅" in sub_msg, "子群通知包含完成图标"),
        ("batch_001" in sub_msg, "子群通知包含任务ID"),
        ("🕸️ 蛛网" in sub_msg, "子群通知包含蛛网签名"),
    ]
    
    all_passed = True
    
    print("主群通知检查:")
    for passed, description in main_checks:
        status = "✅" if passed else "❌"
        print(f"  {status} {description}")
        if not passed:
            all_passed = False
    
    print("\n子Agent群通知检查:")
    for passed, description in sub_checks:
        status = "✅" if passed else "❌"
        print(f"  {status} {description}")
        if not passed:
            all_passed = False
    
    print("\n主群通知预览:")
    print("-" * 40)
    print(main_msg[:200] + "...")
    print("-" * 40)
    
    return all_passed


async def test_message_handler():
    """测试消息处理器"""
    print("\n" + "=" * 60)
    print("测试8: 消息处理器集成测试")
    print("=" * 60)
    
    handler = GroupMessageHandler()
    
    # 测试主群消息
    print("\n场景1: 主群消息处理")
    result = await handler.handle_message(
        message="分析这个视频 https://example.com/video",
        chat_id="user:ou_9df633c624b84d8748c7f60d51ef793d",
        sender="彤哥"
    )
    
    print(f"  动作: {result['action']}")
    print(f"  显示名称: {result['display_name']}")
    print(f"  目标群组: {result.get('target_group', 'N/A')[:30]}...")
    
    passed = (
        result['action'] == 'forward_to_subagent' and
        result['display_name'] == '奇妙果仁' and
        result.get('target_group') == 'oc_56863bc85611b749e32cda49860879e4'
    )
    status = "✅" if passed else "❌"
    print(f"  {status} 主群正确转发到蛛网群")
    
    # 测试子Agent群消息
    print("\n场景2: 子Agent群消息处理")
    result = await handler.handle_message(
        message="抓取这个网站 https://example.com",
        chat_id="oc_56863bc85611b749e32cda49860879e4",
        sender="彤哥"
    )
    
    print(f"  动作: {result['action']}")
    print(f"  显示名称: {result['display_name']}")
    print(f"  人格: {result['persona']}")
    print(f"  Emoji: {result.get('emoji', 'N/A')}")
    
    passed = (
        result['action'] == 'handle_as_subagent' and
        result['display_name'] == '🕸️ 蛛网' and
        result['persona'] == '蛛网' and
        result.get('emoji') == '🕸️'
    )
    status = "✅" if passed else "❌"
    print(f"  {status} 子Agent群正确切换为蛛网人格")
    
    return passed


async def main():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("群人格切换系统测试 - B+A+B方案")
    print("=" * 60)
    print()
    print("B: 显示子Agent名称")
    print("A: 奇妙果仁在子Agent群发消息启动任务（可见）")
    print("B: 同时通知主群和子Agent群")
    print()
    
    results = []
    
    # 运行所有测试
    results.append(("群组配置", test_group_config()))
    results.append(("显示名称", test_display_name()))
    results.append(("人格检测", test_persona_detection()))
    results.append(("群组类型", test_group_type_detection()))
    results.append(("任务路由", test_task_routing()))
    results.append(("转发消息", test_forward_message()))
    results.append(("完成通知", test_completion_notification()))
    results.append(("消息处理", await test_message_handler()))
    
    # 汇总结果
    print("\n" + "=" * 60)
    print("测试汇总")
    print("=" * 60)
    
    passed_count = sum(1 for _, passed in results if passed)
    total_count = len(results)
    
    for name, passed in results:
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"{status} - {name}")
    
    print()
    print(f"总测试数: {total_count}")
    print(f"通过: {passed_count} ✅")
    print(f"失败: {total_count - passed_count} ❌")
    print(f"通过率: {passed_count/total_count*100:.1f}%")
    
    if passed_count == total_count:
        print("\n🎉 所有测试通过！群人格切换系统就绪。")
        return True
    else:
        print(f"\n⚠️ 有 {total_count - passed_count} 个测试未通过。")
        return False


if __name__ == "__main__":
    import asyncio
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
