import logging
import pandas as pd
import time
import random
from datetime import datetime
from typing import Optional, Dict, Any, List
from ..core.data_source import DataSource
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup
import requests

logger = logging.getLogger(__name__)


class WebScraperSource(DataSource):
    """
    网页抓取数据源，支持从网页获取历史数据
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        self.scraper_type = config.get('scraper_type', 'beautifulsoup')  # beautifulsoup 或 selenium
        self.base_url = config.get('base_url', '')
        self.driver = None
        self.timeout = config.get('timeout', 30)
        self.sleep_time = config.get('sleep_time', 2)  # 抓取间隔时间
        self.retries = config.get('retries', 3)
        
        # Selenium特定配置
        self.selenium_config = config.get('selenium_config', {})
        
        # BeautifulSoup配置
        self.headers = config.get('headers', {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
    
    def _get_source_type(self) -> str:
        return 'web_scraper'
    
    def connect(self) -> bool:
        """
        初始化网页抓取器
        """
        try:
            if self.scraper_type == 'selenium':
                # 初始化Selenium WebDriver
                chrome_options = Options()
                
                # 添加配置选项
                if self.selenium_config.get('headless', True):
                    chrome_options.add_argument('--headless')
                chrome_options.add_argument('--disable-gpu')
                chrome_options.add_argument('--no-sandbox')
                chrome_options.add_argument('--disable-dev-shm-usage')
                
                # 设置用户代理
                user_agent = self.selenium_config.get('user_agent', self.headers.get('User-Agent'))
                if user_agent:
                    chrome_options.add_argument(f'user-agent={user_agent}')
                
                # 初始化驱动
                self.driver = webdriver.Chrome(options=chrome_options)
                self.driver.set_page_load_timeout(self.timeout)
                logger.info(f"初始化Selenium WebDriver成功")
            
            # 测试连接
            if self.base_url:
                if self.scraper_type == 'selenium' and self.driver:
                    self.driver.get(self.base_url)
                    logger.info(f"Selenium成功访问 {self.base_url}")
                else:
                    # 使用requests测试
                    response = requests.get(self.base_url, headers=self.headers, timeout=self.timeout)
                    response.raise_for_status()
                    logger.info(f"BeautifulSoup成功访问 {self.base_url}")
            
            self.connected = True
            return True
            
        except Exception as e:
            logger.error(f"初始化网页抓取器失败: {str(e)}")
            self.disconnect()
        
        self.connected = False
        return False
    
    def disconnect(self):
        """
        关闭网页抓取器
        """
        if self.driver:
            try:
                self.driver.quit()
                logger.info("关闭Selenium WebDriver")
            except Exception as e:
                logger.error(f"关闭WebDriver异常: {str(e)}")
            self.driver = None
        self.connected = False
    
    def fetch_ohlcv(self, pair: str, timeframe: str,
                   start_date: Optional[datetime] = None,
                   end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        从网页抓取OHLCV数据
        """
        if not self.connected:
            logger.error("数据源未连接")
            return None
        
        # 尝试多次抓取
        for attempt in range(self.retries):
            try:
                # 根据抓取器类型选择不同的方法
                if self.scraper_type == 'selenium':
                    data = self._scrape_with_selenium(pair, timeframe, start_date, end_date)
                else:
                    data = self._scrape_with_beautifulsoup(pair, timeframe, start_date, end_date)
                
                if data is not None and not data.empty:
                    return data
                    
            except Exception as e:
                logger.error(f"抓取数据失败 (尝试 {attempt+1}/{self.retries}): {str(e)}")
                if attempt < self.retries - 1:
                    # 等待一段时间后重试
                    wait_time = self.sleep_time * (2 ** attempt) + random.uniform(0, 1)
                    logger.info(f"{wait_time:.2f}秒后重试...")
                    time.sleep(wait_time)
            
        logger.error("达到最大重试次数，抓取失败")
        return None
    
    def _scrape_with_beautifulsoup(self, pair: str, timeframe: str,
                                 start_date: Optional[datetime] = None,
                                 end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        使用BeautifulSoup抓取数据
        """
        # 构建URL
        url = self._build_url(pair, timeframe, start_date, end_date)
        
        # 发送请求
        response = requests.get(url, headers=self.headers, timeout=self.timeout)
        response.raise_for_status()
        
        # 解析页面
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 使用配置的选择器提取数据
        data_extractor = self.config.get('data_extractor', {})
        
        # 根据不同的网站结构使用不同的提取方法
        if data_extractor.get('type') == 'table':
            return self._extract_from_table(soup, data_extractor)
        elif data_extractor.get('type') == 'json':
            return self._extract_from_json(soup, data_extractor)
        elif data_extractor.get('type') == 'list':
            return self._extract_from_list(soup, data_extractor)
        else:
            # 默认尝试表格提取
            return self._extract_from_table(soup, data_extractor)
    
    def _scrape_with_selenium(self, pair: str, timeframe: str,
                             start_date: Optional[datetime] = None,
                             end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        使用Selenium抓取数据
        """
        if not self.driver:
            logger.error("Selenium WebDriver未初始化")
            return None
        
        # 构建URL
        url = self._build_url(pair, timeframe, start_date, end_date)
        
        # 访问页面
        self.driver.get(url)
        
        # 等待页面加载完成
        wait = WebDriverWait(self.driver, self.timeout)
        
        # 执行配置的交互操作
        interactions = self.config.get('interactions', [])
        for interaction in interactions:
            try:
                if interaction.get('action') == 'click':
                    element = wait.until(EC.element_to_be_clickable((
                        By.CSS_SELECTOR, interaction.get('selector', '')
                    )))
                    element.click()
                    time.sleep(self.sleep_time)
                elif interaction.get('action') == 'input':
                    element = wait.until(EC.presence_of_element_located((
                        By.CSS_SELECTOR, interaction.get('selector', '')
                    )))
                    element.clear()
                    element.send_keys(interaction.get('value', ''))
                    time.sleep(self.sleep_time)
            except Exception as e:
                logger.warning(f"执行交互操作失败: {str(e)}")
        
        # 等待数据加载
        time.sleep(self.sleep_time * 2)
        
        # 获取页面源码
        page_source = self.driver.page_source
        soup = BeautifulSoup(page_source, 'html.parser')
        
        # 提取数据
        data_extractor = self.config.get('data_extractor', {})
        
        if data_extractor.get('type') == 'table':
            return self._extract_from_table(soup, data_extractor)
        elif data_extractor.get('type') == 'json':
            return self._extract_from_json(soup, data_extractor)
        elif data_extractor.get('type') == 'list':
            return self._extract_from_list(soup, data_extractor)
        else:
            return self._extract_from_table(soup, data_extractor)
    
    def _build_url(self, pair: str, timeframe: str,
                  start_date: Optional[datetime] = None,
                  end_date: Optional[datetime] = None) -> str:
        """
        构建抓取URL
        """
        url_pattern = self.config.get('url_pattern', '')
        
        if not url_pattern and self.base_url:
            # 默认URL模式
            url_pattern = f"{self.base_url}/{{pair}}/{{timeframe}}"
        
        # 替换URL中的参数
        url = url_pattern.replace('{pair}', pair)
        url = url.replace('{timeframe}', timeframe)
        
        # 添加时间参数
        if start_date and '{start_date}' in url:
            date_format = self.config.get('date_format', '%Y-%m-%d')
            url = url.replace('{start_date}', start_date.strftime(date_format))
        
        if end_date and '{end_date}' in url:
            date_format = self.config.get('date_format', '%Y-%m-%d')
            url = url.replace('{end_date}', end_date.strftime(date_format))
        
        return url
    
    def _extract_from_table(self, soup: BeautifulSoup, config: Dict[str, Any]) -> Optional[pd.DataFrame]:
        """
        从HTML表格中提取数据
        """
        try:
            # 获取表格
            table_selector = config.get('table_selector', 'table')
            table = soup.select_one(table_selector)
            
            if not table:
                logger.warning("未找到表格元素")
                return None
            
            # 提取表头
            headers = []
            header_rows = table.select('thead tr')
            if not header_rows:
                header_rows = table.select('tr')[:1]  # 使用第一行作为表头
            
            for row in header_rows:
                for th in row.find_all(['th', 'td']):
                    headers.append(th.text.strip())
            
            # 提取数据行
            data = []
            body_rows = table.select('tbody tr')
            if not body_rows:
                body_rows = table.select('tr')[1:]  # 跳过表头行
            
            for row in body_rows:
                row_data = []
                for td in row.find_all('td'):
                    row_data.append(td.text.strip())
                if row_data:
                    data.append(row_data)
            
            # 创建DataFrame
            df = pd.DataFrame(data, columns=headers[:len(data[0])] if data else [])
            
            # 应用列映射
            column_mapping = config.get('column_mapping', {})
            if column_mapping:
                df = df.rename(columns=column_mapping)
            
            # 处理时间戳
            if 'timestamp' in df.columns:
                date_format = config.get('date_format', '%Y-%m-%d %H:%M:%S')
                df['timestamp'] = pd.to_datetime(df['timestamp'], format=date_format, errors='coerce')
            
            # 转换数值列
            numeric_columns = ['open', 'high', 'low', 'close', 'volume']
            for col in numeric_columns:
                if col in df.columns:
                    # 清理数值字符串
                    df[col] = df[col].str.replace(',', '').str.replace('$', '').str.replace(' ', '')
                    df[col] = pd.to_numeric(df[col], errors='coerce')
            
            return df
            
        except Exception as e:
            logger.error(f"从表格提取数据失败: {str(e)}")
            return None
    
    def _extract_from_json(self, soup: BeautifulSoup, config: Dict[str, Any]) -> Optional[pd.DataFrame]:
        """
        从页面中的JSON数据提取信息
        """
        try:
            # 查找包含JSON数据的脚本标签
            json_selector = config.get('json_selector', 'script[type="application/json"]')
            script_tags = soup.select(json_selector)
            
            import json
            
            for script in script_tags:
                try:
                    # 尝试解析JSON
                    json_data = json.loads(script.string or '')
                    
                    # 使用JSON路径提取数据
                    data_path = config.get('data_path', '')
                    if data_path:
                        # 支持简单的路径导航，如 'data.items'
                        parts = data_path.split('.')
                        current = json_data
                        for part in parts:
                            if isinstance(current, dict) and part in current:
                                current = current[part]
                            else:
                                break
                        else:
                            # 成功导航到数据
                            if isinstance(current, list):
                                df = pd.DataFrame(current)
                                
                                # 应用列映射
                                column_mapping = config.get('column_mapping', {})
                                if column_mapping:
                                    df = df.rename(columns=column_mapping)
                                
                                return df
                except json.JSONDecodeError:
                    continue
            
            logger.warning("未找到有效的JSON数据")
            return None
            
        except Exception as e:
            logger.error(f"从JSON提取数据失败: {str(e)}")
            return None
    
    def _extract_from_list(self, soup: BeautifulSoup, config: Dict[str, Any]) -> Optional[pd.DataFrame]:
        """
        从列表结构提取数据
        """
        try:
            # 获取所有数据项
            item_selector = config.get('item_selector', '.data-item')
            items = soup.select(item_selector)
            
            if not items:
                logger.warning("未找到数据项")
                return None
            
            # 提取字段配置
            fields = config.get('fields', [])
            if not fields:
                logger.warning("未配置字段提取规则")
                return None
            
            # 提取数据
            data = []
            for item in items:
                row_data = {}
                for field in fields:
                    field_name = field.get('name')
                    field_selector = field.get('selector')
                    if field_name and field_selector:
                        element = item.select_one(field_selector)
                        if element:
                            row_data[field_name] = element.text.strip()
                if row_data:
                    data.append(row_data)
            
            # 创建DataFrame
            df = pd.DataFrame(data)
            
            # 处理时间戳
            if 'timestamp' in df.columns:
                date_format = config.get('date_format', '%Y-%m-%d %H:%M:%S')
                df['timestamp'] = pd.to_datetime(df['timestamp'], format=date_format, errors='coerce')
            
            # 转换数值列
            numeric_columns = ['open', 'high', 'low', 'close', 'volume']
            for col in numeric_columns:
                if col in df.columns:
                    df[col] = df[col].str.replace(',', '').str.replace('$', '').str.replace(' ', '')
                    df[col] = pd.to_numeric(df[col], errors='coerce')
            
            return df
            
        except Exception as e:
            logger.error(f"从列表提取数据失败: {str(e)}")
            return None
    
    def is_pair_available(self, pair: str) -> bool:
        """
        检查交易对是否可用
        """
        if not self.connected:
            return False
        
        try:
            # 尝试访问交易对页面
            test_url = self._build_url(pair, '1d')
            
            if self.scraper_type == 'selenium' and self.driver:
                self.driver.get(test_url)
                time.sleep(self.sleep_time)
                # 检查是否有错误信息或数据存在的迹象
                error_selector = self.config.get('error_selector', '')
                if error_selector and self.driver.find_elements(By.CSS_SELECTOR, error_selector):
                    return False
                return True
            else:
                # 使用requests测试
                response = requests.get(test_url, headers=self.headers, timeout=self.timeout)
                response.raise_for_status()
                # 检查页面内容是否包含错误信息
                error_patterns = self.config.get('error_patterns', [])
                for pattern in error_patterns:
                    if pattern.lower() in response.text.lower():
                        return False
                return True
                
        except Exception as e:
            logger.warning(f"检查交易对 {pair} 可用性失败: {str(e)}")
            return False
    
    def get_available_pairs(self) -> List[str]:
        """
        获取所有可用的交易对
        """
        if not self.connected:
            return []
        
        try:
            # 获取交易对列表页面
            pairs_url = self.config.get('pairs_url', self.base_url)
            
            if self.scraper_type == 'selenium' and self.driver:
                self.driver.get(pairs_url)
                time.sleep(self.sleep_time * 2)
                page_source = self.driver.page_source
            else:
                response = requests.get(pairs_url, headers=self.headers, timeout=self.timeout)
                response.raise_for_status()
                page_source = response.text
            
            soup = BeautifulSoup(page_source, 'html.parser')
            
            # 提取交易对
            pair_selector = self.config.get('pair_selector', '.pair-item')
            pair_elements = soup.select(pair_selector)
            
            pairs = []
            for element in pair_elements:
                pair = element.text.strip()
                if pair:
                    pairs.append(pair)
            
            return pairs
            
        except Exception as e:
            logger.error(f"获取可用交易对失败: {str(e)}")
            return []
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取数据源状态
        """
        status = {
            'name': self.name,
            'base_url': self.base_url,
            'scraper_type': self.scraper_type,
            'connected': self.connected,
            'type': 'web_scraper',
        }
        
        # 检查WebDriver状态
        if self.scraper_type == 'selenium' and self.driver:
            try:
                # 尝试执行简单的命令来检查驱动是否正常
                self.driver.title
                status['webdriver_active'] = True
            except:
                status['webdriver_active'] = False
        
        return status
    
    def __del__(self):
        """
        确保在对象销毁时关闭WebDriver
        """
        self.disconnect()