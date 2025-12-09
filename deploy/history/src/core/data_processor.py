import logging
import pandas as pd
import os
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Tuple, Any

from .storage_manager import get_storage_manager

logger = logging.getLogger(__name__)


class DataProcessor:
    """核心数据处理类，负责数据的下载、验证、清洗和存储"""
    
    def __init__(self, exchange_manager):
        self.exchange_manager = exchange_manager
        self.max_workers = exchange_manager.config.MAX_WORKERS
        self.batch_size = exchange_manager.config.BATCH_SIZE
        self.storage_manager = get_storage_manager()
    
    def download_historical_data(self, pairs: List[str], timeframe: str, 
                                 start_date: Optional[datetime] = None,
                                 end_date: Optional[datetime] = None) -> Dict[str, pd.DataFrame]:
        """
        并行下载多个交易对的历史数据
        
        Args:
            pairs: 交易对列表
            timeframe: 时间周期
            start_date: 开始时间
            end_date: 结束时间
            
        Returns:
            交易对数据字典
        """
        results = {}
        failed_pairs = []
        
        logger.info(f"开始下载 {len(pairs)} 个交易对的历史数据，时间周期: {timeframe}")
        
        # 批量处理
        for i in range(0, len(pairs), self.batch_size):
            batch = pairs[i:i + self.batch_size]
            logger.info(f"处理批次 {i//self.batch_size + 1}/{(len(pairs) + self.batch_size - 1)//self.batch_size}")
            
            # 并行下载
            with ThreadPoolExecutor(max_workers=min(self.max_workers, len(batch))) as executor:
                future_to_pair = {
                    executor.submit(self._download_single_pair, pair, timeframe, start_date, end_date): pair
                    for pair in batch
                }
                
                for future in as_completed(future_to_pair):
                    pair = future_to_pair[future]
                    try:
                        data = future.result()
                        if data is not None and not data.empty:
                            # 验证数据
                            if self._validate_data(data, pair, timeframe):
                                # 清洗数据
                                data = self._clean_data(data, timeframe)
                                results[pair] = data
                                logger.info(f"成功下载并处理 {pair} 的数据，共 {len(data)} 条")
                            else:
                                failed_pairs.append(pair)
                                logger.warning(f"数据验证失败: {pair}")
                    except Exception as e:
                        failed_pairs.append(pair)
                        logger.error(f"下载 {pair} 数据失败: {str(e)}")
        
        if failed_pairs:
            logger.warning(f"部分交易对下载失败: {', '.join(failed_pairs)}")
        
        logger.info(f"历史数据下载完成，成功: {len(results)}，失败: {len(failed_pairs)}")
        return results
    
    def _download_single_pair(self, pair: str, timeframe: str, 
                             start_date: Optional[datetime] = None,
                             end_date: Optional[datetime] = None) -> Optional[pd.DataFrame]:
        """
        下载单个交易对的数据，支持多来源自动切换，遵循优先级：聚合平台 > 交易所API > web采集
        """
        # 分段抓取，突破单次请求的最大K线数量限制
        try:
            max_per_req = getattr(self.exchange_manager.config, 'MAX_CANDLES_PER_REQUEST', 1000)
        except Exception:
            max_per_req = 1000
        # 解析时间周期为分钟
        minutes_per_candle = self._parse_timeframe_minutes(timeframe)
        if minutes_per_candle <= 0:
            minutes_per_candle = 60
        # 计算每段跨度
        segment_minutes = max_per_req * minutes_per_candle
        
        # 默认时间范围：若未指定，取最近30天
        if end_date is None:
            end_date = datetime.utcnow()
        if start_date is None:
            start_date = end_date - timedelta(days=30)
        
        segments = []
        cur_start = start_date
        # 保护：避免无限循环
        max_segments = 1000
        seg_count = 0
        while cur_start < end_date and seg_count < max_segments:
            cur_end = cur_start + timedelta(minutes=segment_minutes)
            if cur_end > end_date:
                cur_end = end_date
            # 抓取一段
            chunk = self.exchange_manager.fetch_ohlcv(pair, timeframe, cur_start, cur_end)
            if chunk is None or chunk.empty:
                break
            segments.append(chunk)
            # 下一段起点：上一段最后一个时间戳后一个周期
            try:
                last_ts = chunk['timestamp'].max()
                if isinstance(last_ts, pd.Timestamp):
                    next_start = last_ts.to_pydatetime() + timedelta(minutes=minutes_per_candle)
                else:
                    next_start = last_ts + timedelta(minutes=minutes_per_candle)
            except Exception:
                next_start = cur_end
            # 终止条件避免卡住
            if next_start <= cur_start:
                break
            cur_start = next_start
            seg_count += 1
        
        if not segments:
            return None
        try:
            data = pd.concat(segments, ignore_index=True)
        except Exception:
            # 兜底：单段
            data = segments[0]
        # 排序去重
        try:
            if 'timestamp' in data.columns:
                data = data.sort_values('timestamp').drop_duplicates(subset=['timestamp'])
        except Exception:
            pass
        return data

    def _parse_timeframe_minutes(self, timeframe: str) -> int:
        try:
            if timeframe.endswith('m'):
                return int(timeframe[:-1])
            if timeframe.endswith('h'):
                return int(timeframe[:-1]) * 60
            if timeframe.endswith('d'):
                return int(timeframe[:-1]) * 1440
        except Exception:
            return 0
        return 0
    
    def _validate_data(self, data: pd.DataFrame, pair: str, timeframe: str) -> bool:
        """
        验证数据的真实性、完整性和一致性
        
        1. 检查数据长度
        2. 检查数据完整性（空值）
        3. 检查时间连续性和唯一性
        4. 检查价格有效性
        5. 检查成交量合理性
        6. 检查OHLC数据有效性（开盘价、最高价、最低价、收盘价的合理性）
        """
        # 从配置获取验证参数，如果不存在则使用默认值
        try:
            MIN_DATA_POINTS = getattr(self.exchange_manager.config, 'MIN_DATA_POINTS', 10)
            MAX_PRICE_JUMP_PERCENT = getattr(self.exchange_manager.config, 'MAX_PRICE_JUMP_PERCENT', 0.2)
            MIN_VOLUME = getattr(self.exchange_manager.config, 'MIN_VOLUME', 0)
        except Exception as e:
            logger.warning(f"获取配置参数失败，使用默认值: {str(e)}")
            MIN_DATA_POINTS = 10
            MAX_PRICE_JUMP_PERCENT = 0.2
            MIN_VOLUME = 0
        
        # 检查数据长度
        if len(data) < MIN_DATA_POINTS:
            logger.warning(f"{pair} 数据点不足: {len(data)} < {MIN_DATA_POINTS}")
            return False
        
        # 检查数据完整性 - 确保所有必要的列存在
        required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        for col in required_columns:
            if col not in data.columns:
                logger.warning(f"{pair} 缺少必要的列: {col}")
                return False
        
        # 检查空值
        if data.isnull().values.any():
            null_count = data.isnull().sum().sum()
            logger.warning(f"{pair} 数据存在 {null_count} 个空值")
            # 尝试填充空值
            data = data.fillna(method='ffill').fillna(method='bfill')
            if data.isnull().values.any():
                logger.error(f"{pair} 填充空值后仍然存在缺失数据")
                return False
        
        # 检查时间连续性和唯一性
        # 检查重复的时间戳
        if data['timestamp'].duplicated().any():
            duplicate_count = data['timestamp'].duplicated().sum()
            logger.warning(f"{pair} 存在 {duplicate_count} 个重复的时间戳")
            # 去除重复项
            data = data.drop_duplicates(subset='timestamp', keep='first')
        
        # 检查时间顺序
        if not data['timestamp'].is_monotonic_increasing:
            logger.warning(f"{pair} 时间戳不是单调递增的")
            # 重新排序
            data = data.sort_values('timestamp')
        
        # 检查时间间隔合理性
        expected_rows = self._calculate_expected_rows(data, timeframe)
        if expected_rows > 0:
            # 对于增量更新，允许更高的缺失率
            if len(data) < expected_rows * 0.8:  # 允许20%的缺失
                logger.warning(f"{pair} 数据缺失严重: 实际 {len(data)} 行，期望至少 {int(expected_rows * 0.8)} 行")
                # 对于少量数据的增量更新，可以适当放宽要求
                if len(data) > 5 and len(data) < expected_rows * 0.5:
                    return False
        
        # 检查OHLC数据合理性
        # 确保最高价 >= 收盘价/开盘价 >= 最低价
        if not ((data['high'] >= data['close']) & 
                (data['high'] >= data['open']) & 
                (data['low'] <= data['close']) & 
                (data['low'] <= data['open'])).all():
            logger.warning(f"{pair} OHLC数据不合理（最高价/最低价与开收盘价关系不正确）")
            # 修复不合理的数据点
            data['high'] = data[['high', 'open', 'close']].max(axis=1)
            data['low'] = data[['low', 'open', 'close']].min(axis=1)
        
        # 检查价格合理性
        # 1. 检查价格是否为0或负数
        if (data[['open', 'high', 'low', 'close']] <= 0).any().any():
            logger.warning(f"{pair} 存在价格为0或负数的值")
            # 过滤掉价格为0或负数的行
            valid_price_mask = (data[['open', 'high', 'low', 'close']] > 0).all(axis=1)
            if valid_price_mask.sum() < MIN_DATA_POINTS:
                logger.error(f"{pair} 有效价格数据太少")
                return False
            data = data[valid_price_mask]
        
        # 2. 检查价格跳跃是否异常
        price_changes = data['close'].pct_change().abs()
        if (price_changes > MAX_PRICE_JUMP_PERCENT).any():
            jump_count = (price_changes > MAX_PRICE_JUMP_PERCENT).sum()
            # 如果只有少量异常跳跃，可能是正常的市场波动
            if jump_count > len(data) * 0.1:  # 超过10%的数据点有异常跳跃
                logger.warning(f"{pair} 价格异常跳跃过多: {jump_count} 次")
                return False
        
        # 检查成交量合理性
        # 1. 检查成交量是否为负数
        if (data['volume'] < 0).any():
            logger.warning(f"{pair} 存在负成交量")
            data['volume'] = data['volume'].abs()
        
        # 2. 检查成交量是否过低
        if MIN_VOLUME > 0 and (data['volume'] < MIN_VOLUME).all():
            logger.warning(f"{pair} 成交量全部低于阈值: {MIN_VOLUME}")
            return False
        
        # 3. 检查是否有过多的零成交量
        zero_volume_ratio = (data['volume'] == 0).mean()
        if zero_volume_ratio > 0.5:  # 50%以上成交量为0视为异常
            logger.warning(f"{pair} 零成交量占比过高: {zero_volume_ratio:.2%}")
            return False
        
        logger.info(f"{pair} 数据验证通过")
        return True
    
    def _clean_data(self, data: pd.DataFrame, timeframe: Optional[str] = None) -> pd.DataFrame:
        """
        清洗数据：去除重复项、填充缺失值、排序、修复异常值等
        
        Args:
            data: 需要清洗的数据
            timeframe: 时间周期（可选）
            
        Returns:
            清洗后的数据
        """
        # 复制数据以避免修改原始数据
        cleaned_data = data.copy()
        
        # 确保timestamp列存在且为datetime类型
        if 'timestamp' in cleaned_data.columns:
            # 转换为datetime类型
            if not pd.api.types.is_datetime64_any_dtype(cleaned_data['timestamp']):
                try:
                    cleaned_data['timestamp'] = pd.to_datetime(cleaned_data['timestamp'])
                except Exception as e:
                    logger.error(f"转换时间戳失败: {str(e)}")
            
            # 去除重复的时间戳
            cleaned_data = cleaned_data.drop_duplicates(subset='timestamp', keep='first')
            
            # 按时间排序
            cleaned_data = cleaned_data.sort_values('timestamp')
        
        # 处理OHLC数据
        ohlc_columns = ['open', 'high', 'low', 'close']
        for col in ohlc_columns:
            if col in cleaned_data.columns:
                # 确保是数值类型
                cleaned_data[col] = pd.to_numeric(cleaned_data[col], errors='coerce')
                # 填充缺失值
                cleaned_data[col] = cleaned_data[col].fillna(method='ffill').fillna(method='bfill')
        
        # 处理volume数据
        if 'volume' in cleaned_data.columns:
            # 确保是数值类型
            cleaned_data['volume'] = pd.to_numeric(cleaned_data['volume'], errors='coerce')
            # 填充缺失值（成交量缺失通常填充为0）
            cleaned_data['volume'] = cleaned_data['volume'].fillna(0)
            # 确保成交量不为负数
            cleaned_data['volume'] = cleaned_data['volume'].abs()
        
        # 修复OHLC数据的合理性（确保high >= open/close >= low）
        if all(col in cleaned_data.columns for col in ohlc_columns):
            cleaned_data['high'] = cleaned_data[ohlc_columns].max(axis=1)
            cleaned_data['low'] = cleaned_data[ohlc_columns].min(axis=1)
        
        # 处理极端值（使用IQR方法识别并修复异常值）
        for col in ohlc_columns:
            if col in cleaned_data.columns:
                Q1 = cleaned_data[col].quantile(0.25)
                Q3 = cleaned_data[col].quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - 3 * IQR
                upper_bound = Q3 + 3 * IQR
                
                # 替换极端值
                cleaned_data[col] = cleaned_data[col].clip(lower=lower_bound, upper=upper_bound)
        
        # 重置索引
        cleaned_data = cleaned_data.reset_index(drop=True)
        
        return cleaned_data
    
    def _calculate_expected_rows(self, data: pd.DataFrame, timeframe: str) -> int:
        """
        计算给定时间范围内期望的数据行数
        """
        if len(data) < 2:
            return len(data)
        
        # 解析时间周期
        minutes_per_candle = self._parse_timeframe(timeframe)
        if minutes_per_candle == 0:
            return len(data)
        
        # 计算时间范围
        start_time = data['timestamp'].min()
        end_time = data['timestamp'].max()
        total_minutes = (end_time - start_time).total_seconds() / 60
        
        return int(total_minutes / minutes_per_candle)
    
    def _parse_timeframe(self, timeframe: str) -> int:
        """
        解析时间周期字符串为分钟数
        """
        multipliers = {
            'm': 1,
            'h': 60,
            'd': 1440
        }
        
        for suffix, multiplier in multipliers.items():
            if timeframe.endswith(suffix):
                try:
                    return int(timeframe[:-1]) * multiplier
                except ValueError:
                    return 0
        
        return 0
    
    def get_latest_timestamp(self, symbol: str, interval: str) -> Optional[datetime]:
        """
        获取指定交易对和时间间隔的最新数据时间戳
        
        Args:
            symbol: 交易对
            interval: 时间间隔
            
        Returns:
            最新时间戳，如果没有找到返回None
        """
        try:
            # 1. 优先从存储管理器获取持久化的时间戳
            stored_timestamp = self.storage_manager.get_incremental_timestamp(symbol, interval)
            if stored_timestamp:
                logger.info(f"从存储管理器获取 {symbol} ({interval}) 的最新时间戳: {stored_timestamp}")
                return stored_timestamp
            
            # 2. 如果存储管理器中没有，则从数据文件中读取
            data_dir = getattr(self.exchange_manager.config, 'DATA_DIR', './data')
            
            # 格式化交易对名称，替换斜杠为下划线
            formatted_symbol = symbol.replace('/', '_')
            file_pattern = f"{formatted_symbol}_{interval}"
            
            # 搜索匹配的文件
            latest_timestamp = None
            for root, _, files in os.walk(data_dir):
                for file in files:
                    if file_pattern in file and (file.endswith('.csv') or file.endswith('.json')):
                        try:
                            # 尝试读取文件的最新时间戳
                            file_path = os.path.join(root, file)
                            if file.endswith('.csv'):
                                df = pd.read_csv(file_path)
                                if 'timestamp' in df.columns:
                                    # 尝试转换为datetime
                                    try:
                                        df['timestamp'] = pd.to_datetime(df['timestamp'])
                                        current_max = df['timestamp'].max()
                                        if latest_timestamp is None or current_max > latest_timestamp:
                                            latest_timestamp = current_max
                                    except Exception as e:
                                        logger.warning(f"转换时间戳失败: {str(e)}")
                        except Exception as e:
                            logger.warning(f"读取文件 {file} 失败: {str(e)}")
            
            if latest_timestamp:
                logger.info(f"从文件找到 {symbol} ({interval}) 的最新时间戳: {latest_timestamp}")
                # 将找到的时间戳持久化到存储管理器
                self.storage_manager.update_last_incremental_timestamp(symbol, interval, latest_timestamp)
                return latest_timestamp
            else:
                logger.warning(f"未找到 {symbol} ({interval}) 的历史数据")
                return None
        except Exception as e:
            logger.error(f"获取最新时间戳失败: {str(e)}")
            return None
    
    def incremental_update(self, pairs: List[str], timeframe: str, 
                          existing_data: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
        """
        增量更新历史数据，支持验证现有数据并进行增量采集
        
        Args:
            pairs: 交易对列表
            timeframe: 时间周期
            existing_data: 现有数据字典
            
        Returns:
            更新后的数据字典
        """
        updated_data = {}
        success_count = 0
        failed_count = 0
        
        logger.info(f"开始增量更新 {len(pairs)} 个交易对的数据，时间周期: {timeframe}")
        
        for pair in pairs:
            try:
                if pair in existing_data and not existing_data[pair].empty:
                    logger.info(f"开始增量更新 {pair} 数据")
                    
                    # 1. 验证现有数据
                    if not self._validate_data(existing_data[pair], pair, timeframe):
                        logger.warning(f"{pair} 现有数据验证失败，尝试重新下载")
                        # 如果现有数据无效，尝试重新下载全量数据
                        full_data = self._download_single_pair(pair, timeframe)
                        if full_data is not None and not full_data.empty:
                            if self._validate_data(full_data, pair, timeframe):
                                full_data = self._clean_data(full_data, timeframe)
                                updated_data[pair] = full_data
                                success_count += 1
                                logger.info(f"{pair} 重新下载全量数据成功，共 {len(full_data)} 条")
                            else:
                                failed_count += 1
                                logger.error(f"{pair} 重新下载的数据仍然验证失败")
                        continue
                    
                    # 2. 获取现有数据的最新时间戳
                    last_timestamp = existing_data[pair]['timestamp'].max()
                    current_time = datetime.now()
                    
                    # 计算时间差，避免不必要的更新
                    time_diff = (current_time - last_timestamp).total_seconds() / 60
                    minutes_per_candle = self._parse_timeframe(timeframe)
                    
                    # 如果距离上次更新时间很短且没有新的K线，跳过更新
                    if minutes_per_candle > 0 and time_diff < minutes_per_candle * 0.5:
                        logger.info(f"{pair} 数据已是最新，跳过增量更新")
                        updated_data[pair] = existing_data[pair]
                        success_count += 1
                        continue
                    
                    # 3. 下载新数据
                    logger.info(f"下载 {pair} 从 {last_timestamp} 开始的新数据")
                    new_data = self._download_single_pair(pair, timeframe, last_timestamp + timedelta(minutes=1))
                    
                    if new_data is not None and not new_data.empty:
                        logger.info(f"成功获取 {pair} 新数据，共 {len(new_data)} 条")
                        
                        # 4. 验证并清洗新数据
                        if self._validate_data(new_data, pair, timeframe):
                            new_data = self._clean_data(new_data, timeframe)
                            
                            # 5. 合并数据
                            combined_data = pd.concat([existing_data[pair], new_data])
                            combined_data = self._clean_data(combined_data)
                            
                            # 6. 去重和排序
                            combined_data = combined_data.drop_duplicates(subset='timestamp', keep='first')
                            combined_data = combined_data.sort_values('timestamp')
                            
                            # 7. 再次验证合并后的数据
                            if self._validate_data(combined_data, pair, timeframe):
                                updated_data[pair] = combined_data
                                success_count += 1
                                logger.info(f"成功增量更新 {pair} 数据，新增 {len(new_data)} 条，合并后共 {len(combined_data)} 条")
                                
                                # 8. 更新存储管理器中的时间戳
                                self.storage_manager.save_incremental_timestamp(
                                    pair, timeframe, combined_data['timestamp'].max()
                                )
                            else:
                                failed_count += 1
                                logger.error(f"{pair} 合并后的数据验证失败")
                        else:
                            failed_count += 1
                            logger.warning(f"{pair} 增量数据验证失败")
                    else:
                        # 没有新数据，但现有数据是有效的，直接返回
                        updated_data[pair] = existing_data[pair]
                        success_count += 1
                        logger.info(f"{pair} 没有新数据可更新")
            except Exception as e:
                failed_count += 1
                logger.error(f"增量更新 {pair} 失败: {str(e)}")
        
        logger.info(f"增量更新完成，成功: {success_count}，失败: {failed_count}")
        return updated_data
    
    def process_data(self, pair: str, timeframe: str, 
                    start_date: Optional[datetime] = None, 
                    end_date: Optional[datetime] = None, 
                    update_mode: str = 'full') -> bool:
        """
        处理单个交易对的数据：下载、验证、清洗并保存
        
        Args:
            pair: 交易对
            timeframe: 时间周期
            start_date: 开始时间
            end_date: 结束时间
            update_mode: 更新模式 ('full' 或 'incremental')
            
        Returns:
            是否成功
        """
        try:
            logger.info(f"开始处理 {pair} 数据，时间周期: {timeframe}，更新模式: {update_mode}")
            
            # 获取数据目录 - 使用绝对路径确保正确性
            config_data_dir = getattr(self.exchange_manager.config, 'DATA_DIR', './data')
            data_dir = os.path.abspath(config_data_dir)
            logger.info(f"使用数据目录: {data_dir}")
            
            # 确保数据根目录存在
            if not os.path.exists(data_dir):
                os.makedirs(data_dir, exist_ok=True)
                logger.info(f"创建数据根目录: {data_dir}")
            
            # 格式化交易对名称，替换斜杠为下划线
            formatted_pair = pair.replace('/', '_')
            
            # 构建文件名和路径
            filename = f"{formatted_pair}_{timeframe}.csv"
            
            # 使用binance作为默认交易所目录（与现有目录结构一致）
            exchange_dir = os.path.join(data_dir, 'binance')
            logger.info(f"使用交易所目录: {exchange_dir}")
            
            # 确保交易所目录存在
            if not os.path.exists(exchange_dir):
                os.makedirs(exchange_dir, exist_ok=True)
                logger.info(f"创建交易所目录: {exchange_dir}")
            else:
                logger.info(f"交易所目录已存在: {exchange_dir}")
            
            file_path = os.path.join(exchange_dir, filename)
            logger.info(f"完整文件路径: {file_path}")
            
            # 检查目录权限
            if not os.access(exchange_dir, os.W_OK):
                logger.error(f"没有写入权限: {exchange_dir}")
                # 尝试使用当前工作目录作为备选
                alt_dir = os.path.abspath('./data/binance')
                os.makedirs(alt_dir, exist_ok=True)
                file_path = os.path.join(alt_dir, filename)
                logger.warning(f"使用备选目录: {file_path}")
            
            # 增量更新模式
            if update_mode == 'incremental' and os.path.exists(file_path):
                logger.info(f"增量更新模式: 检查 {pair} 现有数据")
                try:
                    # 读取现有数据
                    existing_data = pd.read_csv(file_path)
                    logger.info(f"成功读取现有数据，共 {len(existing_data)} 条记录")
                    
                    # 确保timestamp列存在并转换为datetime
                    if 'timestamp' not in existing_data.columns:
                        logger.error(f"现有数据缺少timestamp列: {file_path}")
                        # 添加时间戳列作为修复
                        existing_data['timestamp'] = pd.date_range(end=datetime.now(), periods=len(existing_data), freq=f"{timeframe}")
                    else:
                        existing_data['timestamp'] = pd.to_datetime(existing_data['timestamp'])
                    
                    # 获取现有数据的最新时间戳作为开始时间
                    if start_date is None:
                        start_date = existing_data['timestamp'].max() + timedelta(minutes=1)
                        logger.info(f"设置增量更新开始时间: {start_date}")
                    
                    # 下载新数据
                    new_data = self._download_single_pair(pair, timeframe, start_date, end_date)
                    
                    if new_data is not None and not new_data.empty:
                        logger.info(f"成功获取新数据，共 {len(new_data)} 条记录")
                        # 验证并清洗新数据
                        if self._validate_data(new_data, pair, timeframe):
                            new_data = self._clean_data(new_data, timeframe)
                            
                            # 合并数据
                            combined_data = pd.concat([existing_data, new_data])
                            combined_data = self._clean_data(combined_data, timeframe)
                            
                            # 确保必要的列存在
                            if 'symbol' not in combined_data.columns:
                                combined_data['symbol'] = pair
                            
                            # 保存合并后的数据 - 添加详细日志
                            logger.info(f"准备增量保存数据，DataFrame形状: {combined_data.shape}, 路径: {file_path}")
                            combined_data.to_csv(file_path, index=False)
                            
                            # 验证文件是否创建成功
                            if os.path.exists(file_path):
                                file_size = os.path.getsize(file_path) / 1024  # KB
                                logger.info(f"成功增量更新并保存 {pair} 数据到 {file_path}，新增 {len(new_data)} 条，文件大小: {file_size:.2f} KB")
                                
                                # 持久化最新时间戳到存储管理器
                                latest_timestamp = combined_data['timestamp'].max()
                                self.storage_manager.save_incremental_timestamp(pair, timeframe, latest_timestamp)
                                logger.info(f"已持久化 {pair} ({timeframe}) 的最新时间戳: {latest_timestamp}")
                                return True
                            else:
                                logger.error(f"文件增量保存失败，路径不存在: {file_path}")
                                # 尝试直接写入根目录作为备用
                                fallback_path = os.path.join(data_dir, filename)
                                combined_data.to_csv(fallback_path, index=False)
                                logger.warning(f"尝试写入备用路径: {fallback_path}")
                                if os.path.exists(fallback_path):
                                    logger.info(f"备用路径写入成功")
                                    return True
                        else:
                            logger.warning(f"增量更新数据验证失败: {pair}")
                        return False
                    else:
                        logger.info(f"没有新数据可更新: {pair}")
                        return True
                except Exception as e:
                    logger.error(f"增量更新失败: {str(e)}")
                    import traceback
                    traceback.print_exc()
                    # 增量更新失败，回退到全量更新
                    logger.info(f"回退到全量更新模式: {pair}")
            
            # 全量更新模式（或增量失败后的回退）
            logger.info(f"全量更新模式: 下载 {pair} 完整数据")
            data = self._download_single_pair(pair, timeframe, start_date, end_date)
            
            # 验证数据是否存在
            if data is None or data.empty:
                logger.error(f"获取 {pair} 真实市场数据失败，数据为空")
                return False
            
            logger.info(f"成功获取 {pair} 真实市场数据，共 {len(data)} 条记录")
            
            # 验证并清洗数据
            if self._validate_data(data, pair, timeframe):
                data = self._clean_data(data, timeframe)
                
                # 确保必要的列存在
                if 'symbol' not in data.columns:
                    data['symbol'] = pair
                
                # 保存数据 - 添加详细日志
                logger.info(f"准备保存数据，DataFrame形状: {data.shape}, 路径: {file_path}")
                
                # 尝试多种保存方式，确保数据能够写入
                try:
                    data.to_csv(file_path, index=False)
                    logger.info(f"尝试CSV保存完成")
                except Exception as e:
                    logger.error(f"CSV保存失败: {str(e)}")
                    # 尝试不同的CSV格式
                    try:
                        data.to_csv(file_path, index=False, encoding='utf-8')
                        logger.info(f"尝试UTF-8编码CSV保存完成")
                    except Exception as e2:
                        logger.error(f"UTF-8 CSV保存也失败: {str(e2)}")
                
                # 验证文件是否创建成功
                if os.path.exists(file_path):
                    file_size = os.path.getsize(file_path) / 1024  # KB
                    logger.info(f"成功保存 {pair} 数据到 {file_path}，共 {len(data)} 条，文件大小: {file_size:.2f} KB")
                    
                    # 验证文件内容
                    try:
                        test_read = pd.read_csv(file_path)
                        logger.info(f"文件读取验证成功，包含 {len(test_read)} 条记录")
                    except Exception as e:
                        logger.error(f"文件读取验证失败: {str(e)}")
                    
                    # 持久化最新时间戳到存储管理器
                    if not data.empty and 'timestamp' in data.columns:
                        latest_timestamp = data['timestamp'].max()
                        self.storage_manager.save_incremental_timestamp(pair, timeframe, latest_timestamp)
                        logger.info(f"已持久化 {pair} ({timeframe}) 的最新时间戳: {latest_timestamp}")
                        try:
                            row_count = len(data)
                            latest_dt = latest_timestamp if hasattr(latest_timestamp, 'to_pydatetime') == False else latest_timestamp.to_pydatetime()
                            self.storage_manager.save_ohlcv_stats(pair, timeframe, row_count, latest_dt, file_size, file_path)
                        except Exception as e:
                            logger.warning(f"保存历史统计失败: {str(e)}")
                    return True
                else:
                    logger.error(f"文件保存失败，路径不存在: {file_path}")
                    # 尝试直接写入根目录作为备用
                    fallback_path = os.path.join(data_dir, filename)
                    data.to_csv(fallback_path, index=False)
                    logger.warning(f"尝试写入备用路径: {fallback_path}")
                    if os.path.exists(fallback_path):
                        logger.info(f"备用路径写入成功")
                        return True
            else:
                logger.warning(f"全量更新数据验证失败: {pair}")
                return False
                
        except Exception as e:
            logger.error(f"处理 {pair} 数据时出错: {str(e)}")
            import traceback
            traceback.print_exc()
            return False