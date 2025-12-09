import logging
import time
import datetime
from typing import Dict, List, Optional, Any
import re
import json
import math

import requests
from bs4 import BeautifulSoup

from .base_scraper import BaseScraper, register_scraper
from ..utils.exceptions import DataSourceError, RateLimitError

logger = logging.getLogger(__name__)


@register_scraper("coingecko")
class CoinGeckoScraper(BaseScraper):
    """
    CoinGecko网页抓取器
    
    从CoinGecko网站抓取加密货币数据，包括历史价格、交易量等信息
    """
    
    # CoinGecko网站基础URL
    BASE_URL = "https://www.coingecko.com"
    
    # 支持的时间周期
    TIMEFRAME_MAPPING = {
        '1d': 'max',        # 日线数据使用最大值选项
        '1w': 'max',        # 周线数据
        '1m': 'max',        # 月线数据
        '3m': 'max',        # 3个月数据
        '6m': 'max',        # 6个月数据
        '1y': 'max',        # 1年数据
        'max': 'max',       # 全部历史数据
    }
    
    # 默认配置
    DEFAULT_CONFIG = {
        **BaseScraper.DEFAULT_CONFIG,
        'base_url': BASE_URL,
        'chart_data_endpoint': '/coins/{id}/market_chart',
        'coin_list_endpoint': '/en/all',
        'rate_limit_delay': 5.0,  # CoinGecko有严格的速率限制
        'session_renew_interval': 10,  # 每10个请求更新一次会话
    }
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化CoinGecko网页抓取器
        
        Args:
            config: 配置字典
        """
        super().__init__(config)
        
        # 初始化会话
        self.session = requests.Session()
        
        # 缓存币种ID映射
        self.coin_id_map = {}
        self.coin_id_map_last_updated = 0
        
        # 会话计数器
        self.session_request_count = 0
        
        logger.info("CoinGecko网页抓取器初始化完成")
    
    def _make_request(self, url: str, method: str = 'GET', **kwargs) -> requests.Response:
        """
        执行HTTP请求
        
        Args:
            url: 请求URL
            method: 请求方法
            **kwargs: 其他请求参数
            
        Returns:
            请求响应对象
            
        Raises:
            RateLimitError: 当遇到速率限制时
            DataSourceError: 其他数据源错误
        """
        # 检查是否需要更新会话
        if self.session_request_count % self.config['session_renew_interval'] == 0:
            self._renew_session()
        
        # 确保URL是绝对路径
        if not url.startswith('http'):
            url = self.config['base_url'] + url
        
        try:
            logger.debug(f"执行请求: {method} {url}")
            response = self.session.request(method, url, **kwargs)
            
            # 检查响应状态
            if response.status_code == 429:
                # 速率限制
                raise RateLimitError(f"CoinGecko速率限制: {response.text}")
            elif response.status_code == 403:
                # 可能被屏蔽
                logger.error(f"请求被拒绝 (403): {url}")
                # 尝试更新会话
                self._renew_session()
                # 重新抛出错误
                raise DataSourceError(f"访问被拒绝，请检查IP是否被屏蔽")
            elif response.status_code != 200:
                logger.error(f"请求失败，状态码: {response.status_code}, URL: {url}")
                raise DataSourceError(f"请求失败，状态码: {response.status_code}")
            
            # 更新会话请求计数
            self.session_request_count += 1
            
            return response
            
        except requests.RequestException as e:
            logger.error(f"HTTP请求异常: {str(e)}")
            raise DataSourceError(f"HTTP请求异常: {str(e)}")
    
    def _renew_session(self):
        """
        更新会话以避免被屏蔽
        """
        logger.info("更新会话以避免被屏蔽")
        # 创建新会话
        self.session = requests.Session()
        # 重置计数
        self.session_request_count = 0
    
    def _get_coin_id(self, symbol: str) -> str:
        """
        获取币种的CoinGecko ID
        
        Args:
            symbol: 币种符号 (如BTC)
            
        Returns:
            CoinGecko ID
            
        Raises:
            ValueError: 当无法找到币种ID时
        """
        # 先尝试从缓存中获取
        symbol_lower = symbol.lower()
        if symbol_lower in self.coin_id_map:
            return self.coin_id_map[symbol_lower]
        
        # 更新币种ID映射
        self._update_coin_id_map()
        
        # 再次尝试
        if symbol_lower in self.coin_id_map:
            return self.coin_id_map[symbol_lower]
        
        # 如果仍然找不到，尝试直接搜索
        logger.warning(f"币种 {symbol} ID未找到，尝试搜索")
        coin_id = self._search_coin_id(symbol)
        
        if not coin_id:
            raise ValueError(f"无法找到币种 {symbol} 的CoinGecko ID")
        
        # 更新缓存
        self.coin_id_map[symbol_lower] = coin_id
        return coin_id
    
    def _update_coin_id_map(self):
        """
        更新币种ID映射
        """
        current_time = time.time()
        
        # 检查缓存是否新鲜（缓存1天）
        if current_time - self.coin_id_map_last_updated < 86400 and self.coin_id_map:
            logger.debug("使用缓存的币种ID映射")
            return
        
        logger.info("更新币种ID映射")
        
        try:
            # 请求币种列表页面
            response = self._request_with_retry(self.config['coin_list_endpoint'])
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 查找所有币种行
            coin_rows = soup.select('tbody tr')
            
            new_coin_map = {}
            for row in coin_rows:
                # 获取币种符号
                symbol_elem = row.select_one('.tw-flex .tw-items-center:nth-child(3)')
                if not symbol_elem:
                    continue
                
                symbol = symbol_elem.text.strip().lower()
                
                # 获取币种链接
                link_elem = row.select_one('a.coin-name-link')
                if not link_elem:
                    continue
                
                href = link_elem.get('href', '')
                # 提取ID (格式: /en/coins/{id})
                match = re.search(r'/en/coins/([^/]+)', href)
                if match:
                    coin_id = match.group(1)
                    new_coin_map[symbol] = coin_id
            
            # 更新映射
            self.coin_id_map = new_coin_map
            self.coin_id_map_last_updated = current_time
            
            logger.info(f"成功更新 {len(self.coin_id_map)} 个币种ID")
            
        except Exception as e:
            logger.error(f"更新币种ID映射失败: {str(e)}")
            # 如果已经有缓存，继续使用
            if not self.coin_id_map:
                raise DataSourceError(f"无法获取币种ID映射: {str(e)}")
    
    def _search_coin_id(self, symbol: str) -< str | None:
        """
        搜索币种ID
        
        Args:
            symbol: 币种符号
            
        Returns:
            币种ID或None
        """
        try:
            # 使用搜索页面
            search_url = f"{self.config['base_url']}/en/search"
            params = {'q': symbol}
            response = self._request_with_retry(search_url, params=params)
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 查找搜索结果
            result_elem = soup.select_one('.coin-table tbody tr')
            if not result_elem:
                return None
            
            # 检查符号是否匹配
            symbol_elem = result_elem.select_one('.tw-flex .tw-items-center:nth-child(3)')
            if not symbol_elem or symbol_elem.text.strip().lower() != symbol.lower():
                return None
            
            # 提取ID
            link_elem = result_elem.select_one('a.coin-name-link')
            if not link_elem:
                return None
            
            href = link_elem.get('href', '')
            match = re.search(r'/en/coins/([^/]+)', href)
            if match:
                return match.group(1)
            
        except Exception as e:
            logger.error(f"搜索币种ID失败 {symbol}: {str(e)}")
        
        return None
    
    def fetch_markets(self) -> List[Dict[str, Any]]:
        """
        获取所有可用交易对
        
        Returns:
            交易对信息列表
        """
        markets = []
        
        try:
            # 更新币种ID映射
            self._update_coin_id_map()
            
            # 为每个币种创建USDT交易对
            for symbol_lower, coin_id in self.coin_id_map.items():
                market = {
                    'id': f"{coin_id}_usd",
                    'symbol': f"{symbol_lower.upper()}/USD",
                    'base': symbol_lower.upper(),
                    'quote': 'USD',
                    'active': True,
                    'info': {
                        'coingecko_id': coin_id,
                    }
                }
                markets.append(market)
                
                # 也添加BTC交易对
                market_btc = {
                    'id': f"{coin_id}_btc",
                    'symbol': f"{symbol_lower.upper()}/BTC",
                    'base': symbol_lower.upper(),
                    'quote': 'BTC',
                    'active': True,
                    'info': {
                        'coingecko_id': coin_id,
                    }
                }
                markets.append(market_btc)
            
            logger.info(f"获取到 {len(markets)} 个交易对")
            
        except Exception as e:
            logger.error(f"获取市场数据失败: {str(e)}")
            raise
        
        return markets
    
    def fetch_ohlcv(self, symbol: str, timeframe: str, since: Optional[int] = None,
                   limit: Optional[int] = None, **kwargs) -> List[List]:
        """
        获取OHLCV数据
        
        Args:
            symbol: 交易对 (如 BTC/USD)
            timeframe: 时间周期 (支持 1d, 1w, 1m, 3m, 6m, 1y, max)
            since: 开始时间戳（毫秒）
            limit: 数据量限制
            **kwargs: 其他参数
            
        Returns:
            OHLCV数据列表 [[timestamp, open, high, low, close, volume], ...]
        """
        try:
            # 解析交易对
            try:
                base, quote = symbol.split('/')
            except ValueError:
                raise ValueError(f"无效的交易对格式: {symbol}。应为 'BASE/QUOTE' 格式")
            
            # 验证时间周期
            if timeframe not in self.TIMEFRAME_MAPPING:
                raise ValueError(f"不支持的时间周期: {timeframe}")
            
            # 获取币种ID
            coin_id = self._get_coin_id(base)
            
            # 准备图表数据URL
            chart_url = f"{self.config['base_url']}{self.config['chart_data_endpoint'].format(id=coin_id)}"
            
            # 确定时间范围参数
            days = 365  # 默认1年
            if timeframe == '1d':
                days = 1
            elif timeframe == '1w':
                days = 7
            elif timeframe == '1m':
                days = 30
            elif timeframe == '3m':
                days = 90
            elif timeframe == '6m':
                days = 180
            elif timeframe == '1y':
                days = 365
            elif timeframe == 'max':
                days = 9999
            
            # 准备查询参数
            params = {
                'vs_currency': quote.lower(),
                'days': days,
            }
            
            # 执行请求
            response = self._request_with_retry(chart_url, params=params)
            
            # 解析HTML页面
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 查找图表数据
            chart_data = None
            
            # 方法1: 查找包含图表数据的脚本标签
            script_tags = soup.select('script')
            for script in script_tags:
                script_text = script.string
                if script_text:
                    # 尝试查找价格和交易量数据
                    price_match = re.search(r'\s*var\s+chartData\s*=\s*(\[.*?\]);', script_text, re.DOTALL)
                    if price_match:
                        try:
                            chart_data = json.loads(price_match.group(1))
                            break
                        except json.JSONDecodeError:
                            pass
                    
                    # 方法2: 查找包含价格数据的JSON字符串
                    price_data_match = re.search(r'"prices":\s*(\[.*?\])', script_text, re.DOTALL)
                    volume_data_match = re.search(r'"total_volumes":\s*(\[.*?\])', script_text, re.DOTALL)
                    
                    if price_data_match and volume_data_match:
                        try:
                            prices = json.loads(price_data_match.group(1))
                            volumes = json.loads(volume_data_match.group(1))
                            # 合并价格和交易量数据
                            chart_data = []
                            for price_point, volume_point in zip(prices, volumes):
                                # 确保时间戳匹配
                                if price_point[0] == volume_point[0]:
                                    chart_data.append([
                                        price_point[0],  # 时间戳
                                        price_point[1],  # 价格
                                        volume_point[1], # 交易量
                                    ])
                            break
                        except json.JSONDecodeError:
                            pass
            
            # 如果找不到数据，尝试替代方法
            if not chart_data:
                # 尝试从页面中的表格获取数据
                table_rows = soup.select('table tbody tr')
                if table_rows:
                    logger.debug("尝试从表格中提取数据")
                    chart_data = self._extract_data_from_table(table_rows, quote)
            
            # 如果仍然没有数据，抛出错误
            if not chart_data:
                raise DataSourceError("无法从页面提取图表数据")
            
            # 转换为OHLCV格式
            ohlcv_data = []
            
            # 方法1: 数据已经包含OHLCV
            if chart_data and len(chart_data) > 0:
                if len(chart_data[0]) >= 6:  # 假设格式: [timestamp, open, high, low, close, volume]
                    ohlcv_data = chart_data
                else:
                    # 方法2: 只有价格和交易量，需要计算OHLC
                    for point in chart_data:
                        timestamp = point[0]
                        close_price = float(point[1])
                        # 对于网页抓取，我们可能只有收盘价，用收盘价替代所有价格
                        ohlcv_data.append([
                            timestamp,
                            close_price,  # open
                            close_price,  # high
                            close_price,  # low
                            close_price,  # close
                            float(point[2]) if len(point) > 2 else 0,  # volume
                        ])
            
            # 应用时间过滤器
            if since:
                ohlcv_data = [item for item in ohlcv_data if item[0] >= since]
            
            # 应用限制
            if limit and len(ohlcv_data) > limit:
                ohlcv_data = ohlcv_data[-limit:]
            
            logger.info(f"从CoinGecko获取 {symbol} {timeframe} 数据 {len(ohlcv_data)} 条")
            
            return ohlcv_data
            
        except RateLimitError:
            raise
        except Exception as e:
            logger.error(f"获取OHLCV数据失败 {symbol} {timeframe}: {str(e)}")
            raise DataSourceError(f"获取OHLCV数据失败: {str(e)}")
    
    def _extract_data_from_table(self, rows: List[Any], quote: str) -> List[List]:
        """
        从表格中提取数据
        
        Args:
            rows: HTML表格行
            quote: 计价货币
            
        Returns:
            原始数据点列表
        """
        data = []
        
        for row in rows:
            try:
                # 尝试提取日期
                date_cell = row.select_one('td:nth-child(1)')
                if not date_cell:
                    continue
                
                date_str = date_cell.text.strip()
                try:
                    # 尝试不同的日期格式
                    date_formats = ['%b %d, %Y', '%Y-%m-%d', '%d/%m/%Y']
                    timestamp = None
                    
                    for fmt in date_formats:
                        try:
                            dt = datetime.datetime.strptime(date_str, fmt)
                            timestamp = int(dt.timestamp() * 1000)
                            break
                        except ValueError:
                            continue
                    
                    if timestamp is None:
                        continue
                    
                except Exception:
                    continue
                
                # 尝试提取价格
                price_cell = row.select_one('td:nth-child(2)')
                if not price_cell:
                    continue
                
                price_str = price_cell.text.strip().replace('$', '').replace(',', '')
                try:
                    price = float(price_str)
                except ValueError:
                    continue
                
                # 尝试提取交易量
                volume_cell = row.select_one('td:nth-child(3)')
                volume = 0
                if volume_cell:
                    volume_str = volume_cell.text.strip().replace('$', '').replace(',', '')
                    try:
                        # 处理K, M, B后缀
                        if 'K' in volume_str:
                            volume = float(volume_str.replace('K', '')) * 1000
                        elif 'M' in volume_str:
                            volume = float(volume_str.replace('M', '')) * 1000000
                        elif 'B' in volume_str:
                            volume = float(volume_str.replace('B', '')) * 1000000000
                        else:
                            volume = float(volume_str)
                    except ValueError:
                        volume = 0
                
                data.append([timestamp, price, volume])
                
            except Exception as e:
                logger.debug(f"从表格行提取数据失败: {str(e)}")
                continue
        
        return data
    
    def fetch_trades(self, symbol: str, since: Optional[int] = None,
                    limit: Optional[int] = None, **kwargs) -> List[Dict[str, Any]]:
        """
        获取交易历史数据
        
        注意：CoinGecko网页版可能不提供详细的交易历史数据
        此方法提供模拟数据或有限的历史数据
        
        Args:
            symbol: 交易对
            since: 开始时间戳（毫秒）
            limit: 数据量限制
            **kwargs: 其他参数
            
        Returns:
            交易数据列表
        """
        logger.warning("CoinGecko网页版可能不提供详细的交易历史数据")
        
        # 默认返回空列表
        return []
    
    def fetch_price(self, symbol: str, **kwargs) -> float:
        """
        获取最新价格
        
        Args:
            symbol: 交易对
            **kwargs: 其他参数
            
        Returns:
            最新价格
        """
        try:
            # 解析交易对
            base, quote = symbol.split('/')
            
            # 获取币种ID
            coin_id = self._get_coin_id(base)
            
            # 请求币种页面
            coin_url = f"{self.config['base_url']}/en/coins/{coin_id}"
            response = self._request_with_retry(coin_url)
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 尝试查找价格元素
            price_selector = f'.tw-flex.tw-items-baseline .tw-text-3xl.tw-font-semibold'  # 主要价格
            price_elem = soup.select_one(price_selector)
            
            if not price_elem:
                # 尝试其他选择器
                alternative_selectors = [
                    '.coin-price',
                    '.price',
                    '[data-price-target]',
                    '.text-3xl',
                ]
                
                for selector in alternative_selectors:
                    price_elem = soup.select_one(selector)
                    if price_elem:
                        break
            
            if not price_elem:
                # 尝试从图表数据中获取最新价格
                ohlcv_data = self.fetch_ohlcv(symbol, '1d', limit=1)
                if ohlcv_data:
                    return ohlcv_data[-1][4]  # 返回收盘价
                
                raise DataSourceError("无法找到价格元素")
            
            # 提取价格文本
            price_text = price_elem.text.strip()
            
            # 清理价格文本
            price_str = re.sub(r'[^0-9.]', '', price_text)
            
            # 转换为浮点数
            price = float(price_str)
            
            logger.info(f"从CoinGecko获取 {symbol} 最新价格: {price}")
            
            return price
            
        except Exception as e:
            logger.error(f"获取最新价格失败 {symbol}: {str(e)}")
            raise DataSourceError(f"获取最新价格失败: {str(e)}")
    
    def close(self):
        """
        关闭会话并清理资源
        """
        logger.info("关闭CoinGecko网页抓取器")
        if self.session:
            self.session.close()
        super().close()


# 确保正确处理错误
class DataFetchError(Exception):
    """数据获取错误"""
    pass