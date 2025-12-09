#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
扩展币种支持脚本

此脚本用于扩展系统支持的币种范围，测试大量币种的添加和价格获取功能。
"""

import os
import sys
import time
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.services.currency_service import get_currency_service
from src.services.history_service import HistoryService
import config

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("currency_expansion.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class CurrencyExpansionTool:
    """币种扩展工具类"""
    
    def __init__(self, config):
        self.config = config
        self.currency_service = get_currency_service(config)
        self.history_service = HistoryService(config)
        
        # 批量操作配置
        self.batch_size = 10
        self.max_workers = 5
        self.retry_delay = 2
    
    def load_candidate_currencies(self, file_path=None):
        """加载候选币种列表"""
        # 如果提供了文件路径，从文件加载
        if file_path and os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    return [line.strip() for line in f if line.strip()]
            except Exception as e:
                logger.error(f"从文件加载币种列表失败: {str(e)}")
        
        # 默认候选币种列表
        # 主流加密货币
        mainstream = [
            'BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'SOL/USDT', 'XRP/USDT',
            'ADA/USDT', 'DOGE/USDT', 'AVAX/USDT', 'DOT/USDT', 'LINK/USDT',
            'LTC/USDT', 'BCH/USDT', 'UNI/USDT', 'XLM/USDT', 'TRX/USDT',
            'MATIC/USDT', 'ALGO/USDT', 'ATOM/USDT', 'VET/USDT', 'FIL/USDT'
        ]
        
        # 二层解决方案
        layer2 = [
            'ARB/USDT', 'OP/USDT', 'MATIC/USDT', 'SOL/USDT', 'AVAX/USDT',
            'BCH/USDT', 'LTC/USDT', 'XMR/USDT', 'AAVE/USDT', 'MKR/USDT'
        ]
        
        # DeFi代币
        defi = [
            'AAVE/USDT', 'MKR/USDT', 'COMP/USDT', 'CRV/USDT', 'SNX/USDT',
            'UNI/USDT', 'SUSHI/USDT', 'YFI/USDT', '1INCH/USDT', 'CAKE/USDT'
        ]
        
        # 中国相关币种
        china_related = [
            'HT/USDT', 'OKB/USDT', 'BUSD/USDT', 'QTUM/USDT', 'NEO/USDT'
        ]
        
        # 合并并去重
        all_currencies = list(set(mainstream + layer2 + defi + china_related))
        logger.info(f"加载了 {len(all_currencies)} 个候选币种")
        
        return all_currencies
    
    def test_currency_support(self, symbol):
        """测试单个币种的支持情况"""
        result = {
            'symbol': symbol,
            'supported': False,
            'added': False,
            'price_available': False,
            'price': None,
            'error': None
        }
        
        try:
            # 检查是否已支持
            if self.currency_service.is_pair_supported(symbol):
                result['supported'] = True
                logger.debug(f"币种 {symbol} 已支持")
            else:
                # 尝试添加
                added = self.currency_service.add_pair(symbol)
                result['added'] = added
                if added:
                    logger.info(f"成功添加币种: {symbol}")
                else:
                    logger.warning(f"无法添加币种: {symbol}")
            
            # 尝试获取价格
            if result['supported'] or result['added']:
                price_info = self.history_service.get_currency_price(symbol)
                if price_info and 'price' in price_info and price_info['price'] > 0:
                    result['price_available'] = True
                    result['price'] = price_info['price']
                    logger.info(f"成功获取 {symbol} 价格: {price_info['price']}")
        
        except Exception as e:
            error_msg = str(e)
            result['error'] = error_msg
            logger.error(f"测试币种 {symbol} 时出错: {error_msg}")
        
        return result
    
    def batch_test_currencies(self, currencies):
        """批量测试币种支持"""
        results = []
        success_count = 0
        failure_count = 0
        
        # 使用线程池并行测试
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有任务
            future_to_currency = {
                executor.submit(self.test_currency_support, currency): currency 
                for currency in currencies
            }
            
            # 处理结果
            for future in as_completed(future_to_currency):
                currency = future_to_currency[future]
                try:
                    result = future.result()
                    results.append(result)
                    
                    # 统计成功和失败
                    if result['price_available']:
                        success_count += 1
                    else:
                        failure_count += 1
                    
                    # 输出进度
                    total = success_count + failure_count
                    if total % 5 == 0:
                        logger.info(f"进度: 测试 {total}/{len(currencies)} 个币种, 成功: {success_count}, 失败: {failure_count}")
                    
                    # 添加延迟避免请求过快
                    time.sleep(0.5)
                    
                except Exception as e:
                    logger.error(f"处理币种 {currency} 结果时出错: {str(e)}")
                    failure_count += 1
        
        # 输出统计信息
        logger.info(f"批量测试完成: 总币种数 {len(currencies)}, 成功获取价格 {success_count}, 失败 {failure_count}")
        
        return results
    
    def generate_report(self, results):
        """生成测试报告"""
        report = {
            'total': len(results),
            'success_count': sum(1 for r in results if r['price_available']),
            'supported_count': sum(1 for r in results if r['supported']),
            'added_count': sum(1 for r in results if r['added']),
            'failure_count': sum(1 for r in results if not r['price_available']),
            'successful_pairs': [r for r in results if r['price_available']],
            'failed_pairs': [r for r in results if not r['price_available']]
        }
        
        # 计算成功率
        report['success_rate'] = (report['success_count'] / report['total'] * 100) if report['total'] > 0 else 0
        
        # 保存报告到文件
        with open('currency_expansion_report.txt', 'w', encoding='utf-8') as f:
            f.write("币种扩展测试报告\n")
            f.write("=" * 50 + "\n")
            f.write(f"测试时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"总测试币种数: {report['total']}\n")
            f.write(f"成功获取价格: {report['success_count']} ({report['success_rate']:.1f}%)\n")
            f.write(f"原本支持的币种: {report['supported_count']}\n")
            f.write(f"成功添加的币种: {report['added_count']}\n")
            f.write(f"获取价格失败: {report['failure_count']}\n")
            f.write("\n成功获取价格的币种:")
            for pair in report['successful_pairs']:
                f.write(f"\n  - {pair['symbol']}: ${pair['price']}")
            f.write("\n\n获取价格失败的币种:")
            for pair in report['failed_pairs']:
                f.write(f"\n  - {pair['symbol']}: {pair.get('error', '未知错误')}")
        
        logger.info(f"报告已保存到 currency_expansion_report.txt")
        return report
    
    def run_expansion(self, file_path=None, limit=None):
        """运行币种扩展测试"""
        logger.info("开始币种扩展测试...")
        
        # 加载候选币种
        currencies = self.load_candidate_currencies(file_path)
        
        # 限制测试数量（如果指定）
        if limit:
            currencies = currencies[:limit]
            logger.info(f"限制测试数量为 {limit}")
        
        # 批量测试
        results = self.batch_test_currencies(currencies)
        
        # 生成报告
        report = self.generate_report(results)
        
        # 输出摘要
        logger.info("\n=== 币种扩展测试摘要 ===")
        logger.info(f"总测试币种数: {report['total']}")
        logger.info(f"成功获取价格: {report['success_count']} ({report['success_rate']:.1f}%)")
        logger.info(f"成功率: {report['success_rate']:.1f}%")
        logger.info("详细报告请查看 currency_expansion_report.txt")
        
        return report


def main():
    """主函数"""
    # 设置测试配置
    config.MAX_RETRIES = 2
    config.TIMEOUT = 10
    
    # 创建扩展工具实例
    expansion_tool = CurrencyExpansionTool(config)
    
    # 运行扩展测试
    # 注意：设置limit=10进行快速测试，实际使用时可以移除限制
    expansion_tool.run_expansion(limit=10)


if __name__ == '__main__':
    main()