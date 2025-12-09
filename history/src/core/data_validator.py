import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any

logger = logging.getLogger(__name__)


class DataValidator:
    """
    数据验证器，负责验证OHLCV数据的真实性、完整性和一致性
    """
    
    def __init__(self, config):
        self.config = config
        # 验证配置参数
        self.min_data_points = config.MIN_DATA_POINTS
        self.max_gap_seconds = config.MAX_GAP_SECONDS
        self.max_price_jump_percent = config.MAX_PRICE_JUMP_PERCENT
        self.min_volume = config.MIN_VOLUME
    
    def validate_data(self, df: pd.DataFrame, pair: str, 
                     timeframe: str) -> Dict[str, Any]:
        """
        全面验证OHLCV数据
        """
        validation_results = {
            'pair': pair,
            'timeframe': timeframe,
            'timestamp': datetime.now(),
            'data_points': len(df),
            'valid': True,
            'issues': [],
            'metrics': {}
        }
        
        if df.empty:
            validation_results['valid'] = False
            validation_results['issues'].append('空数据集')
            return validation_results
        
        # 基本数据类型验证
        type_validation = self._validate_data_types(df)
        validation_results['metrics']['type_validation'] = type_validation
        if not type_validation['valid']:
            validation_results['valid'] = False
            validation_results['issues'].extend(type_validation['issues'])
        
        # 数据完整性验证
        integrity_validation = self._validate_integrity(df, timeframe)
        validation_results['metrics']['integrity'] = integrity_validation
        if not integrity_validation['valid']:
            validation_results['valid'] = False
            validation_results['issues'].extend(integrity_validation['issues'])
        
        # 数据一致性验证
        consistency_validation = self._validate_consistency(df)
        validation_results['metrics']['consistency'] = consistency_validation
        if not consistency_validation['valid']:
            validation_results['valid'] = False
            validation_results['issues'].extend(consistency_validation['issues'])
        
        # 数据真实性验证
        authenticity_validation = self._validate_authenticity(df)
        validation_results['metrics']['authenticity'] = authenticity_validation
        if not authenticity_validation['valid']:
            validation_results['valid'] = False
            validation_results['issues'].extend(authenticity_validation['issues'])
        
        # 计算数据质量分数
        validation_results['quality_score'] = self._calculate_quality_score(validation_results)
        
        logger.info(f"数据验证完成 - {pair} {timeframe}: 有效={validation_results['valid']}, "
                   f"质量分数={validation_results['quality_score']:.2f}, 问题数量={len(validation_results['issues'])}")
        
        return validation_results
    
    def _validate_data_types(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        验证数据类型是否正确
        """
        issues = []
        required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        numeric_columns = ['open', 'high', 'low', 'close', 'volume']
        
        # 检查必需的列
        missing_columns = set(required_columns) - set(df.columns)
        if missing_columns:
            issues.append(f"缺少必需的列: {', '.join(missing_columns)}")
        
        # 验证数值列的数据类型
        for col in numeric_columns:
            if col in df.columns:
                if not pd.api.types.is_numeric_dtype(df[col]):
                    issues.append(f"列 {col} 不是数值类型")
                if df[col].isna().any():
                    issues.append(f"列 {col} 包含NaN值")
                if (df[col] < 0).any():
                    issues.append(f"列 {col} 包含负值")
        
        # 验证timestamp列
        if 'timestamp' in df.columns:
            if not pd.api.types.is_datetime64_any_dtype(df['timestamp']):
                issues.append("timestamp列不是日期时间类型")
        
        return {
            'valid': len(issues) == 0,
            'issues': issues
        }
    
    def _validate_integrity(self, df: pd.DataFrame, timeframe: str) -> Dict[str, Any]:
        """
        验证数据完整性
        """
        issues = []
        
        # 检查数据点数量
        if len(df) < self.min_data_points:
            issues.append(f"数据点数量不足: {len(df)}，最少需要 {self.min_data_points}")
        
        # 检查时间序列连续性
        if 'timestamp' in df.columns and len(df) > 1:
            # 排序数据
            sorted_df = df.sort_values('timestamp')
            
            # 计算时间间隔
            time_diffs = sorted_df['timestamp'].diff().dropna()
            time_diffs_seconds = time_diffs.dt.total_seconds()
            
            # 计算预期的时间间隔
            expected_interval = self._get_timeframe_seconds(timeframe)
            
            # 检查过大的时间间隔（数据缺失）
            if expected_interval > 0:
                max_expected_gap = expected_interval * 1.5  # 允许一定的误差
                large_gaps = time_diffs_seconds[time_diffs_seconds > max_expected_gap]
                
                if not large_gaps.empty:
                    largest_gap = large_gaps.max()
                    gap_percent = (len(large_gaps) / len(time_diffs)) * 100
                    issues.append(f"数据存在较大间隙，最大间隙 {largest_gap:.0f}秒，总间隙占比 {gap_percent:.2f}%")
            
            # 检查数据是否有序
            if not df['timestamp'].is_monotonic_increasing:
                issues.append("时间戳不是单调递增的")
            
            # 检查是否有重复的时间戳
            if df['timestamp'].duplicated().any():
                duplicate_count = df['timestamp'].duplicated().sum()
                issues.append(f"存在重复的时间戳: {duplicate_count}个")
        
        # 检查数据是否足够新
        if 'timestamp' in df.columns and not df.empty:
            latest_date = df['timestamp'].max()
            days_old = (datetime.now() - latest_date.to_pydatetime()).days
            
            if days_old > 30:
                issues.append(f"数据过于陈旧，最新数据是 {days_old} 天前的")
        
        return {
            'valid': len(issues) == 0,
            'issues': issues,
            'stats': {
                'total_points': len(df),
                'time_range': {
                    'start': df['timestamp'].min().isoformat() if 'timestamp' in df.columns and not df.empty else None,
                    'end': df['timestamp'].max().isoformat() if 'timestamp' in df.columns and not df.empty else None
                }
            }
        }
    
    def _validate_consistency(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        验证数据一致性
        """
        issues = []
        
        # 检查价格的一致性（high >= open/close/low, low <= open/close/high）
        if all(col in df.columns for col in ['open', 'high', 'low', 'close']):
            # 检查high是否大于等于其他价格
            if (df['high'] < df[['open', 'low', 'close']].max(axis=1)).any():
                issues.append("high价格不是该时间周期的最高价")
            
            # 检查low是否小于等于其他价格
            if (df['low'] > df[['open', 'high', 'close']].min(axis=1)).any():
                issues.append("low价格不是该时间周期的最低价")
        
        # 检查价格跳变是否合理
        if 'close' in df.columns and len(df) > 1:
            price_changes = df['close'].pct_change().dropna() * 100
            large_jumps = abs(price_changes) > self.max_price_jump_percent
            
            if large_jumps.any():
                max_jump = abs(price_changes).max()
                jump_count = large_jumps.sum()
                issues.append(f"检测到不合理的价格跳变，最大跳变 {max_jump:.2f}%，共 {jump_count} 次")
        
        # 检查交易量是否异常
        if 'volume' in df.columns:
            # 检查是否有过多的零交易量
            zero_volume_ratio = (df['volume'] == 0).mean()
            if zero_volume_ratio > 0.5:
                issues.append(f"零交易量占比过高: {zero_volume_ratio:.2%}")
            
            # 检查交易量突变
            if len(df) > 20:  # 数据量足够大时才进行此检查
                volume_median = df['volume'].median()
                volume_mean = df['volume'].mean()
                volume_std = df['volume'].std()
                
                # 检测异常大的交易量
                if volume_std > 0:  # 避免除以零
                    z_scores = (df['volume'] - volume_mean) / volume_std
                    extreme_volumes = abs(z_scores) > 5
                    
                    if extreme_volumes.any():
                        issues.append(f"检测到异常交易量: {extreme_volumes.sum()} 次")
        
        return {
            'valid': len(issues) == 0,
            'issues': issues
        }
    
    def _validate_authenticity(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        验证数据真实性
        """
        issues = []
        
        # 检查价格是否在合理范围内
        price_columns = ['open', 'high', 'low', 'close']
        valid_price_columns = [col for col in price_columns if col in df.columns]
        
        if valid_price_columns:
            price_data = df[valid_price_columns].stack()
            
            # 检查价格是否为零或极小
            if (price_data < self.min_volume).any():
                issues.append("检测到价格为零或极小值")
            
            # 检查价格是否合理（不是异常大的值）
            price_median = price_data.median()
            if price_median > 0:  # 避免除以零
                price_ratio = price_data / price_median
                # 检测异常高的价格（超过中位数的1000倍）
                if (price_ratio > 1000).any():
                    issues.append("检测到异常高的价格值")
        
        # 检查数据是否有可疑模式
        if len(df) > 100 and 'close' in df.columns:
            # 检查是否有过多相同的收盘价
            close_unique_ratio = df['close'].nunique() / len(df)
            if close_unique_ratio < 0.1:
                issues.append(f"收盘价重复率过高: {close_unique_ratio:.2%}")
        
        return {
            'valid': len(issues) == 0,
            'issues': issues
        }
    
    def _calculate_quality_score(self, validation_results: Dict[str, Any]) -> float:
        """
        计算数据质量分数（0-100）
        """
        score = 100.0
        metrics = validation_results['metrics']
        
        # 类型验证扣分
        if 'type_validation' in metrics and not metrics['type_validation']['valid']:
            score -= 30
        
        # 完整性验证扣分
        if 'integrity' in metrics and not metrics['integrity']['valid']:
            # 根据数据点数量调整分数
            data_points = validation_results['data_points']
            if data_points < self.min_data_points:
                score -= (1 - min(1.0, data_points / self.min_data_points)) * 20
            
            # 根据间隙数量扣分
            if 'stats' in metrics['integrity']:
                # 可以根据更详细的统计信息进一步调整分数
                pass
        
        # 一致性验证扣分
        if 'consistency' in metrics and not metrics['consistency']['valid']:
            score -= 25
        
        # 真实性验证扣分
        if 'authenticity' in metrics and not metrics['authenticity']['valid']:
            score -= 25
        
        return max(0, min(100, score))  # 确保分数在0-100范围内
    
    def _get_timeframe_seconds(self, timeframe: str) -> int:
        """
        获取时间周期对应的秒数
        """
        multipliers = {
            'm': 60,
            'h': 3600,
            'd': 86400
        }
        
        for suffix, multiplier in multipliers.items():
            if timeframe.endswith(suffix):
                try:
                    return int(timeframe[:-1]) * multiplier
                except ValueError:
                    return 0
        
        return 0
    
    def repair_data(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
        """
        尝试修复数据中的常见问题
        """
        repairs = []
        repaired_df = df.copy()
        
        # 排序数据
        if 'timestamp' in repaired_df.columns:
            if not repaired_df['timestamp'].is_monotonic_increasing:
                repaired_df = repaired_df.sort_values('timestamp')
                repairs.append("按时间戳排序数据")
        
        # 删除重复的时间戳
        if 'timestamp' in repaired_df.columns:
            initial_len = len(repaired_df)
            repaired_df = repaired_df.drop_duplicates('timestamp', keep='first')
            if len(repaired_df) < initial_len:
                repairs.append(f"删除了 {initial_len - len(repaired_df)} 个重复的时间戳")
        
        # 填充NaN值
        for col in ['open', 'high', 'low', 'close', 'volume']:
            if col in repaired_df.columns:
                if repaired_df[col].isna().any():
                    # 对于价格列，使用前一个有效值填充
                    if col != 'volume':
                        repaired_df[col] = repaired_df[col].fillna(method='ffill')
                        repairs.append(f"填充了 {col} 列中的NaN值")
                    else:
                        # 对于交易量，填充为0
                        repaired_df[col] = repaired_df[col].fillna(0)
                        repairs.append(f"将交易量列中的NaN值填充为0")
        
        # 修复价格的一致性
        if all(col in repaired_df.columns for col in ['open', 'high', 'low', 'close']):
            # 确保high是最大值
            max_price = repaired_df[['open', 'high', 'low', 'close']].max(axis=1)
            if (repaired_df['high'] != max_price).any():
                repaired_df['high'] = max_price
                repairs.append("修复了high价格以确保它是最大值")
            
            # 确保low是最小值
            min_price = repaired_df[['open', 'high', 'low', 'close']].min(axis=1)
            if (repaired_df['low'] != min_price).any():
                repaired_df['low'] = min_price
                repairs.append("修复了low价格以确保它是最小值")
        
        # 将负值替换为0
        for col in ['open', 'high', 'low', 'close', 'volume']:
            if col in repaired_df.columns:
                if (repaired_df[col] < 0).any():
                    repaired_df[col] = repaired_df[col].clip(lower=0)
                    repairs.append(f"将 {col} 列中的负值替换为0")
        
        logger.info(f"数据修复完成: {len(repairs)} 项修复")
        return repaired_df, repairs