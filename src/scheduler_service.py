"""定时任务服务"""
import sys
from pathlib import Path
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
import pytz
import logging

from src.core_logic import DailyAIScholarCore
from src.utils import get_beijing_date

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 北京时间时区
BEIJING_TZ = pytz.timezone('Asia/Shanghai')


def job_select_and_summarize():
    """06:00 任务：选文和总结"""
    logger.info("=" * 60)
    logger.info("开始执行 06:00 任务：选文和总结")
    logger.info("=" * 60)
    
    try:
        core = DailyAIScholarCore()
        result = core.select_and_summarize_paper()
        
        if result.get('success'):
            logger.info(f"✅ 任务执行成功: {result}")
        else:
            logger.error(f"❌ 任务执行失败: {result.get('message')}")
    
    except Exception as e:
        logger.error(f"❌ 任务执行异常: {e}", exc_info=True)


def job_send_email():
    """07:00 任务：发送邮件"""
    logger.info("=" * 60)
    logger.info("开始执行 07:00 任务：发送邮件")
    logger.info("=" * 60)
    
    try:
        core = DailyAIScholarCore()
        result = core.send_daily_email()
        
        if result.get('success'):
            logger.info(f"✅ 任务执行成功: {result}")
        else:
            logger.error(f"❌ 任务执行失败: {result.get('message')}")
    
    except Exception as e:
        logger.error(f"❌ 任务执行异常: {e}", exc_info=True)


def main():
    """启动定时任务服务"""
    logger.info("启动 Daily AI Scholar 定时任务服务...")
    
    scheduler = BlockingScheduler(timezone=BEIJING_TZ)
    
    # 06:00 选文和总结
    scheduler.add_job(
        job_select_and_summarize,
        trigger=CronTrigger(hour=6, minute=0, timezone=BEIJING_TZ),
        id='select_and_summarize',
        name='选文和总结',
        replace_existing=True
    )
    
    # 07:00 发送邮件
    scheduler.add_job(
        job_send_email,
        trigger=CronTrigger(hour=7, minute=0, timezone=BEIJING_TZ),
        id='send_email',
        name='发送邮件',
        replace_existing=True
    )
    
    logger.info("定时任务已注册:")
    logger.info("  - 06:00 (北京时间): 选文和总结")
    logger.info("  - 07:00 (北京时间): 发送邮件")
    logger.info("服务运行中...")
    
    try:
        scheduler.start()
    except KeyboardInterrupt:
        logger.info("收到中断信号，正在关闭服务...")
        scheduler.shutdown()
        logger.info("服务已关闭")


if __name__ == "__main__":
    main()

