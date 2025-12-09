import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List, Tuple
from scipy import stats

logger = logging.getLogger(__name__)


class EnhancedDataValidator:
    """
    增强版数据验证器，提供全面的数据真实性、完整性和一致性验证
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config or {}
        
        # 验证配置参数
        self.missing_threshold = self.config.get('missing_threshold', 0.05)  # 缺失值阈值
        self.duplicate_threshold = self.config.get('duplicate_threshold', 0.01)  # 重复值阈值
        self.outlier_threshold = self.config.get('outlier_threshold', 3.0)  # 异常值标准差阈值
        self.volume_threshold = self.config.get('volume_threshold', 0.0)  # 交易量最小阈值
        self.price_jump_threshold = self.config.get('price_jump_threshold', 0.1)  # 价格跳跃阈值
        self.time_gap_threshold = self.config.get('time_gap_threshold', 3600)  # 时间间隔阈值（秒）
        
        # 启用的验证器列表
        self.enabled_validators = self.config.get('enabled_validators', {
            'basic': True,
            'completeness': True,
            'consistency': True,
            'authenticity': True,
            'statistical': True
        })
    
    def validate_data(self, df: pd.DataFrame, pair: str, timeframe: str,
                     source_name: str = 'unknown') -> Dict[str, Any]:
        """
        执行全面的数据验证
        
        Args:
            df: 待验证的DataFrame
            pair: 交易对
            timeframe: 时间周期
            source_name: 数据源名称
            
        Returns:
            验证结果字典，包含验证状态和详细信息
        """
        if df is None or df.empty:
            return {
                'valid': False,
                'pair': pair,
                'timeframe': timeframe,
                'source': source_name,
                'error': '空数据框',
                'timestamp': datetime.now().isoformat()
            }
        
        # 验证结果
        results = {
            'valid': True,
            'pair': pair,
            'timeframe': timeframe,
            'source': source_name,
            'timestamp': datetime.now().isoformat(),
            'basic_stats': self._get_basic_stats(df),
            'issues': [],
            'fixes': []
        }
        
        try:
            # 执行各种验证
            validations = []
            
            # 基本格式验证
            if self.enabled_validators.get('basic', True):
                basic_result = self._validate_basic_format(df)
                validations.append(basic_result)
                if not basic_result['valid']:
                    results['issues'].extend(basic_result['issues'])
            
            # 完整性验证
            if self.enabled_validators.get('completeness', True):
                completeness_result = self._validate_completeness(df, timeframe)
                validations.append(completeness_result)
                if not completeness_result['valid']:
                    results['issues'].extend(completeness_result['issues'])
            
            # 一致性验证
            if self.enabled_validators.get('consistency', True):
                consistency_result = self._validate_consistency(df)
                validations.append(consistency_result)
                if not consistency_result['valid']:
                    results['issues'].extend(consistency_result['issues'])
            
            # 真实性验证
            if self.enabled_validators.get('authenticity', True):
                authenticity_result = self._validate_authenticity(df, pair, timeframe)
                validations.append(authenticity_result)
                if not authenticity_result['valid']:
                    results['issues'].extend(authenticity_result['issues'])
            
            # 统计分析验证
            if self.enabled_validators.get('statistical', True):
                statistical_result = self._validate_statistical_properties(df)
                validations.append(statistical_result)
                if not statistical_result['valid']:
                    results['issues'].extend(statistical_result['issues'])
            
            # 总体验证状态
            results['valid'] = all(v['valid'] for v in validations)
            
            # 问题严重性分析
            self._analyze_issue_severity(results)
            
        except Exception as e:
            logger.error(f"验证数据时出错: {str(e)}")
            results['valid'] = False
            results['error'] = str(e)
        
        return results
    
    def _get_basic_stats(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        获取数据的基本统计信息
        """
        stats = {
            'records_count': len(df),
            'date_range': {
                'start': df['timestamp'].min().isoformat() if 'timestamp' in df else None,
                'end': df['timestamp'].max().isoformat() if 'timestamp' in df else None
            }
        }
        
        # 价格统计
        price_cols = ['open', 'high', 'low', 'close']
        for col in price_cols:
            if col in df:
                stats[f'{col}_stats'] = {
                    'min': float(df[col].min()) if df[col].notna().any() else None,
                    'max': float(df[col].max()) if df[col].notna().any() else None,
                    'mean': float(df[col].mean()) if df[col].notna().any() else None,
                    'std': float(df[col].std()) if df[col].notna().any() else None
                }
        
        # 交易量统计
        if 'volume' in df:
            stats['volume_stats'] = {
                'min': float(df['volume'].min()) if df['volume'].notna().any() else None,
                'max': float(df['volume'].max()) if df['volume'].notna().any() else None,
                'mean': float(df['volume'].mean()) if df['volume'].notna().any() else None,
                'zero_count': int((df['volume'] == 0).sum())
            }
        
        return stats
    
    def _validate_basic_format(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        验证数据的基本格式
        """
        issues = []
        valid = True
        
        # 必需列检查
        required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        for col in required_columns:
            if col not in df.columns:
                issues.append({
                    'type': 'missing_column',
                    'column': col,
                    'severity': 'critical'
                })
                valid = False
        
        if 'timestamp' in df:
            # 时间戳类型检查
            if not pd.api.types.is_datetime64_any_dtype(df['timestamp']):
                try:
                    # 尝试转换为datetime
                    df['timestamp'] = pd.to_datetime(df['timestamp'])
                    issues.append({
                        'type': 'column_type',
                        'column': 'timestamp',
                        'message': '已将时间戳列转换为datetime类型',
                        'severity': 'warning'
                    })
                except:
                    issues.append({
                        'type': 'column_type',
                        'column': 'timestamp',
                        'message': '时间戳列无法转换为datetime类型',
                        'severity': 'critical'
                    })
                    valid = False
            
            # 时间戳唯一性检查
            if df['timestamp'].duplicated().any():
                duplicate_count = df['timestamp'].duplicated().sum()
                severity = 'critical' if duplicate_count / len(df) > self.duplicate_threshold else 'warning'
                issues.append({
                    'type': 'duplicate_timestamps',
                    'count': duplicate_count,
                    'percentage': float(duplicate_count / len(df) * 100),
                    'severity': severity
                })
                valid = valid and (severity != 'critical')
            
            # 时间戳排序检查
            if not df['timestamp'].is_monotonic_increasing:
                issues.append({
                    'type': 'unsorted_timestamps',
                    'severity': 'warning'
                })
                # 虽然是警告，但仍视为有效数据
        
        # 数值列检查
        numeric_columns = ['open', 'high', 'low', 'close', 'volume']
        for col in numeric_columns:
            if col in df:
                # 检查是否为数值类型
                if not pd.api.types.is_numeric_dtype(df[col]):
                    try:
                        # 尝试转换为数值
                        df[col] = pd.to_numeric(df[col], errors='coerce')
                        issues.append({
                            'type': 'column_type',
                            'column': col,
                            'message': f'已将{col}列转换为数值类型',
                            'severity': 'warning'
                        })
                    except:
                        issues.append({
                            'type': 'column_type',
                            'column': col,
                            'message': f'{col}列无法转换为数值类型',
                            'severity': 'critical'
                        })
                        valid = False
                
                # 检查缺失值
                missing_count = df[col].isna().sum()
                if missing_count > 0:
                    missing_percent = missing_count / len(df) * 100
                    severity = 'critical' if missing_percent > self.missing_threshold * 100 else 'warning'
                    issues.append({
                        'type': 'missing_values',
                        'column': col,
                        'count': missing_count,
                        'percentage': float(missing_percent),
                        'severity': severity
                    })
                    valid = valid and (severity != 'critical')
                
                # 价格列特殊检查
                if col in ['open', 'high', 'low', 'close']:
                    # 检查负值
                    if (df[col] < 0).any():
                        neg_count = (df[col] < 0).sum()
                        issues.append({
                            'type': 'negative_values',
                            'column': col,
                            'count': neg_count,
                            'severity': 'critical'
                        })
                        valid = False
                
                # 交易量特殊检查
                if col == 'volume':
                    # 检查负值（交易量不能为负）
                    if (df[col] < 0).any():
                        neg_count = (df[col] < 0).sum()
                        issues.append({
                            'type': 'negative_values',
                            'column': col,
                            'count': neg_count,
                            'severity': 'critical'
                        })
                        valid = False
        
        return {
            'valid': valid,
            'issues': issues,
            'validator': 'basic_format'
        }
    
    def _validate_completeness(self, df: pd.DataFrame, timeframe: str) -> Dict[str, Any]:
        """
        验证数据的完整性（时间连续性）
        """
        issues = []
        valid = True
        
        if 'timestamp' not in df:
            return {
                'valid': False,
                'issues': [{'type': 'missing_timestamp', 'severity': 'critical'}],
                'validator': 'completeness'
            }
        
        # 确保时间戳已排序
        if not df['timestamp'].is_monotonic_increasing:
            df = df.sort_values('timestamp').reset_index(drop=True)
        
        # 计算期望的时间间隔
        expected_interval = self._get_timeframe_interval(timeframe)
        
        # 计算实际的时间间隔
        df['time_diff'] = df['timestamp'].diff().dt.total_seconds()
        
        # 查找缺失的时间点
        missing_periods = []
        start_idx = 1  # 跳过第一个NaN值
        
        for idx in range(start_idx, len(df)):
            actual_diff = df['time_diff'].iloc[idx]
            
            if actual_diff > expected_interval * (1 + 0.1):  # 允许10%的误差
                # 计算缺失的周期数
                missing_count = int(actual_diff / expected_interval) - 1
                
                if missing_count > 0:
                    # 记录缺失的时间段
                    for i in range(1, missing_count + 1):
                        missing_time = df['timestamp'].iloc[idx - 1] + timedelta(seconds=expected_interval * i)
                        missing_periods.append({
                            'timestamp': missing_time,
                            'previous': df['timestamp'].iloc[idx - 1],
                            'next': df['timestamp'].iloc[idx],
                            'gap_seconds': float(actual_diff)
                        })
        
        # 计算缺失率
        total_expected_periods = int((df['timestamp'].iloc[-1] - df['timestamp'].iloc[0]).total_seconds() / expected_interval) + 1
        total_actual_periods = len(df)
        missing_rate = (total_expected_periods - total_actual_periods) / total_expected_periods if total_expected_periods > 0 else 0
        
        if missing_rate > 0:
            severity = 'critical' if missing_rate > self.missing_threshold else 'warning'
            issues.append({
                'type': 'missing_time_periods',
                'missing_count': len(missing_periods),
                'missing_rate': float(missing_rate * 100),
                'total_expected': total_expected_periods,
                'total_actual': total_actual_periods,
                'severity': severity
            })
            valid = valid and (severity != 'critical')
            
            # 如果缺失的时间段太多，只记录前几个
            if len(missing_periods) > 10:
                issues[-1]['sample_missing_periods'] = missing_periods[:10]
                issues[-1]['more_missing_periods'] = len(missing_periods) - 10
            else:
                issues[-1]['missing_periods'] = missing_periods
        
        # 检查数据开始和结束时间
        now = datetime.now().timestamp()
        latest_timestamp = df['timestamp'].max().timestamp()
        
        # 检查数据是否过时
        time_since_latest = now - latest_timestamp
        if time_since_latest > 2 * 24 * 3600:  # 超过2天
            issues.append({
                'type': 'stale_data',
                'hours_since_latest': float(time_since_latest / 3600),
                'severity': 'warning'
            })
        
        return {
            'valid': valid,
            'issues': issues,
            'validator': 'completeness'
        }
    
    def _validate_consistency(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        验证数据的一致性
        """
        issues = []
        valid = True
        
        # OHLC一致性检查
        price_columns = ['open', 'high', 'low', 'close']
        all_price_columns_exist = all(col in df.columns for col in price_columns)
        
        if all_price_columns_exist:
            # 检查high是否大于等于open、low、close
            invalid_high = ((df['high'] < df['open']) | 
                          (df['high'] < df['low']) | 
                          (df['high'] < df['close'])).sum()
            
            if invalid_high > 0:
                issues.append({
                    'type': 'invalid_ohlc',
                    'description': 'high价格小于其他价格',
                    'count': invalid_high,
                    'severity': 'critical'
                })
                valid = False
            
            # 检查low是否小于等于open、high、close
            invalid_low = ((df['low'] > df['open']) | 
                         (df['low'] > df['high']) | 
                         (df['low'] > df['close'])).sum()
            
            if invalid_low > 0:
                issues.append({
                    'type': 'invalid_ohlc',
                    'description': 'low价格大于其他价格',
                    'count': invalid_low,
                    'severity': 'critical'
                })
                valid = False
            
            # 检查极端价格跳跃
            for col in ['open', 'close']:
                if col in df.columns:
                    # 计算价格变化百分比
                    df[f'{col}_pct_change'] = df[col].pct_change()
                    
                    # 查找异常大的价格变化
                    large_jumps = (abs(df[f'{col}_pct_change']) > self.price_jump_threshold)
                    jump_count = large_jumps.sum()
                    
                    if jump_count > 0:
                        # 获取异常跳跃的样本
                        jump_samples = df[large_jumps][['timestamp', col, f'{col}_pct_change']].head(5)
                        jump_samples_list = []
                        for _, row in jump_samples.iterrows():
                            jump_samples_list.append({
                                'timestamp': row['timestamp'].isoformat(),
                                'value': float(row[col]),
                                'pct_change': float(row[f'{col}_pct_change'] * 100)
                            })
                        
                        issues.append({
                            'type': 'price_jump',
                            'column': col,
                            'threshold': float(self.price_jump_threshold * 100),
                            'count': jump_count,
                            'sample_jumps': jump_samples_list,
                            'severity': 'warning'  # 价格跳跃可能是真实的，所以设为warning
                        })
        
        # 交易量一致性检查
        if 'volume' in df.columns:
            # 检查长时间的零交易量
            zero_volume_windows = self._detect_zero_volume_windows(df)
            if zero_volume_windows:
                severity = 'critical' if len(zero_volume_windows) > 5 else 'warning'
                issues.append({
                    'type': 'zero_volume_windows',
                    'windows': zero_volume_windows,
                    'count': len(zero_volume_windows),
                    'severity': severity
                })
                valid = valid and (severity != 'critical')
        
        return {
            'valid': valid,
            'issues': issues,
            'validator': 'consistency'
        }
    
    def _validate_authenticity(self, df: pd.DataFrame, pair: str, timeframe: str) -> Dict[str, Any]:
        """
        验证数据的真实性
        """
        issues = []
        valid = True
        
        # 检查异常的价格模式
        price_anomalies = self._detect_price_anomalies(df)
        if price_anomalies:
            issues.extend(price_anomalies)
            # 如果有critical级别的异常，则标记为无效
            if any(anomaly.get('severity') == 'critical' for anomaly in price_anomalies):
                valid = False
        
        # 检查异常的交易量模式
        volume_anomalies = self._detect_volume_anomalies(df)
        if volume_anomalies:
            issues.extend(volume_anomalies)
            # 如果有critical级别的异常，则标记为无效
            if any(anomaly.get('severity') == 'critical' for anomaly in volume_anomalies):
                valid = False
        
        # 检查数据点分布的自然性
        distribution_issues = self._check_distribution_naturalness(df)
        if distribution_issues:
            issues.extend(distribution_issues)
        
        return {
            'valid': valid,
            'issues': issues,
            'validator': 'authenticity'
        }
    
    def _validate_statistical_properties(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        验证数据的统计特性
        """
        issues = []
        valid = True
        
        # 使用Z-score检测异常值
        numeric_columns = ['open', 'high', 'low', 'close', 'volume']
        for col in numeric_columns:
            if col in df.columns:
                # 计算Z-score
                z_scores = np.abs(stats.zscore(df[col].dropna()))
                outliers = np.where(z_scores > self.outlier_threshold)[0]
                
                if len(outliers) > 0:
                    # 计算异常值比例
                    outlier_ratio = len(outliers) / len(df[col].dropna())
                    severity = 'critical' if outlier_ratio > 0.05 else 'warning'
                    
                    # 获取异常值样本
                    outlier_samples = []
                    for i, idx in enumerate(outliers[:5]):  # 只取前5个样本
                        outlier_samples.append({
                            'index': int(idx),
                            'value': float(df[col].iloc[idx]),
                            'z_score': float(z_scores[idx])
                        })
                    
                    issues.append({
                        'type': 'statistical_outlier',
                        'column': col,
                        'count': len(outliers),
                        'ratio': float(outlier_ratio * 100),
                        'z_score_threshold': float(self.outlier_threshold),
                        'sample_outliers': outlier_samples,
                        'severity': severity
                    })
                    valid = valid and (severity != 'critical')
        
        # 检查价格的波动性是否合理
        if 'close' in df.columns and len(df) > 20:
            # 计算收益率
            returns = df['close'].pct_change().dropna()
            
            # 计算波动率
            volatility = returns.std() * np.sqrt(365 * 24 * 60)  # 年化波动率
            
            # 检查异常低的波动率
            if volatility < 0.01:
                issues.append({
                    'type': 'abnormal_volatility',
                    'description': '异常低的波动率',
                    'volatility': float(volatility * 100),
                    'severity': 'warning'
                })
            
            # 检查异常高的波动率
            if volatility > 5.0:  # 500%年化波动率
                issues.append({
                    'type': 'abnormal_volatility',
                    'description': '异常高的波动率',
                    'volatility': float(volatility * 100),
                    'severity': 'critical'
                })
                valid = False
        
        return {
            'valid': valid,
            'issues': issues,
            'validator': 'statistical'
        }
    
    def fix_data(self, df: pd.DataFrame, validation_results: Dict[str, Any]) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
        """
        根据验证结果修复数据问题
        
        Args:
            df: 原始数据
            validation_results: 验证结果
            
        Returns:
            (修复后的数据, 修复操作列表)
        """
        if df is None or df.empty:
            return df, []
        
        # 创建数据副本以避免修改原始数据
        fixed_df = df.copy()
        fixes = []
        
        # 获取需要修复的问题
        issues = validation_results.get('issues', [])
        
        try:
            # 按问题类型进行修复
            for issue in issues:
                issue_type = issue.get('type')
                severity = issue.get('severity', 'warning')
                
                # 只修复非critical级别的问题，或者用户明确要求修复critical问题
                # 这里我们尝试修复所有可修复的问题
                if issue_type == 'duplicate_timestamps':
                    # 处理重复的时间戳
                    initial_len = len(fixed_df)
                    fixed_df = fixed_df.drop_duplicates(subset=['timestamp'], keep='first')
                    removed_count = initial_len - len(fixed_df)
                    
                    if removed_count > 0:
                        fixes.append({
                            'type': 'remove_duplicates',
                            'count': removed_count,
                            'description': '移除了重复的时间戳记录'
                        })
                
                elif issue_type == 'unsorted_timestamps':
                    # 对时间戳进行排序
                    fixed_df = fixed_df.sort_values('timestamp').reset_index(drop=True)
                    fixes.append({
                        'type': 'sort_timestamps',
                        'description': '按时间戳对数据进行了排序'
                    })
                
                elif issue_type == 'missing_values':
                    # 处理缺失值
                    column = issue.get('column')
                    if column in fixed_df.columns:
                        # 对于价格列，使用前值填充
                        if column in ['open', 'high', 'low', 'close']:
                            fixed_df[column] = fixed_df[column].fillna(method='ffill').fillna(method='bfill')
                            fixes.append({
                                'type': 'fill_missing_values',
                                'column': column,
                                'method': 'ffill_then_bfill',
                                'description': f'使用前向和后向填充修复了{column}列的缺失值'
                            })
                        # 对于交易量列，使用0填充
                        elif column == 'volume':
                            fixed_df[column] = fixed_df[column].fillna(0)
                            fixes.append({
                                'type': 'fill_missing_values',
                                'column': column,
                                'method': 'fill_zero',
                                'description': '使用0填充修复了交易量列的缺失值'
                            })
                
                elif issue_type == 'negative_values':
                    # 修复负值
                    column = issue.get('column')
                    if column in fixed_df.columns:
                        # 对于价格列，将负值转换为绝对值
                        if column in ['open', 'high', 'low', 'close']:
                            neg_mask = fixed_df[column] < 0
                            if neg_mask.any():
                                fixed_df.loc[neg_mask, column] = fixed_df.loc[neg_mask, column].abs()
                                fixes.append({
                                    'type': 'fix_negative_values',
                                    'column': column,
                                    'count': neg_mask.sum(),
                                    'description': f'将{column}列的负值转换为绝对值'
                                })
                        # 对于交易量列，将负值设置为0
                        elif column == 'volume':
                            neg_mask = fixed_df[column] < 0
                            if neg_mask.any():
                                fixed_df.loc[neg_mask, column] = 0
                                fixes.append({
                                    'type': 'fix_negative_values',
                                    'column': column,
                                    'count': neg_mask.sum(),
                                    'description': '将交易量列的负值设置为0'
                                })
                
                elif issue_type == 'invalid_ohlc':
                    # 修复OHLC一致性问题
                    if all(col in fixed_df.columns for col in ['open', 'high', 'low', 'close']):
                        # 确保high是最大值
                        max_price = fixed_df[['open', 'high', 'low', 'close']].max(axis=1)
                        high_mask = fixed_df['high'] != max_price
                        if high_mask.any():
                            fixed_df.loc[high_mask, 'high'] = max_price[high_mask]
                            fixes.append({
                                'type': 'fix_ohlc_consistency',
                                'column': 'high',
                                'count': high_mask.sum(),
                                'description': '修复了high价格小于其他价格的情况'
                            })
                        
                        # 确保low是最小值
                        min_price = fixed_df[['open', 'high', 'low', 'close']].min(axis=1)
                        low_mask = fixed_df['low'] != min_price
                        if low_mask.any():
                            fixed_df.loc[low_mask, 'low'] = min_price[low_mask]
                            fixes.append({
                                'type': 'fix_ohlc_consistency',
                                'column': 'low',
                                'count': low_mask.sum(),
                                'description': '修复了low价格大于其他价格的情况'
                            })
                
                elif issue_type == 'statistical_outlier' and severity != 'critical':
                    # 温和处理非严重异常值
                    column = issue.get('column')
                    if column in fixed_df.columns:
                        # 使用分位数方法限制异常值
                        q_low = fixed_df[column].quantile(0.01)
                        q_high = fixed_df[column].quantile(0.99)
                        
                        # 限制值到1%和99%分位数之间
                        clipped_df = fixed_df[column].clip(lower=q_low, upper=q_high)
                        clipped_mask = fixed_df[column] != clipped_df
                        
                        if clipped_mask.any():
                            fixed_df[column] = clipped_df
                            fixes.append({
                                'type': 'clip_outliers',
                                'column': column,
                                'count': clipped_mask.sum(),
                                'lower_quantile': 0.01,
                                'upper_quantile': 0.99,
                                'description': f'将{column}列的异常值限制在1%-99%分位数之间'
                            })
            
            # 全局修复：确保数据类型正确
            for col in ['open', 'high', 'low', 'close', 'volume']:
                if col in fixed_df.columns:
                    fixed_df[col] = pd.to_numeric(fixed_df[col], errors='coerce')
            
            # 确保时间戳类型正确
            if 'timestamp' in fixed_df.columns:
                fixed_df['timestamp'] = pd.to_datetime(fixed_df['timestamp'], errors='coerce')
            
            # 移除仍然包含NaN的行
            initial_len = len(fixed_df)
            fixed_df = fixed_df.dropna(subset=['timestamp', 'open', 'high', 'low', 'close'])
            removed_nan_rows = initial_len - len(fixed_df)
            
            if removed_nan_rows > 0:
                fixes.append({
                    'type': 'remove_nan_rows',
                    'count': removed_nan_rows,
                    'description': '移除了包含NaN值的关键列的行'
                })
            
        except Exception as e:
            logger.error(f"修复数据时出错: {str(e)}")
        
        return fixed_df, fixes
    
    def _analyze_issue_severity(self, results: Dict[str, Any]):
        """
        分析问题的严重性并添加到结果中
        """
        issues = results.get('issues', [])
        
        # 统计各级别问题数量
        severity_count = {'critical': 0, 'warning': 0, 'info': 0}
        for issue in issues:
            severity = issue.get('severity', 'warning')
            if severity in severity_count:
                severity_count[severity] += 1
        
        results['severity_summary'] = severity_count
        
        # 确定总体质量评级
        if severity_count['critical'] > 0:
            results['quality_rating'] = 'poor'
        elif severity_count['warning'] > 5:
            results['quality_rating'] = 'fair'
        else:
            results['quality_rating'] = 'good'
    
    def _get_timeframe_interval(self, timeframe: str) -> int:
        """
        根据时间周期获取时间间隔（秒）
        """
        timeframe_mapping = {
            '1s': 1,
            '1m': 60,
            '5m': 300,
            '15m': 900,
            '30m': 1800,
            '1h': 3600,
            '2h': 7200,
            '4h': 14400,
            '6h': 21600,
            '8h': 28800,
            '12h': 43200,
            '1d': 86400,
            '3d': 259200,
            '1w': 604800,
            '1M': 2592000
        }
        
        return timeframe_mapping.get(timeframe, 86400)  # 默认1天
    
    def _detect_zero_volume_windows(self, df: pd.DataFrame, window_size: int = 10) -> List[Dict[str, Any]]:
        """
        检测连续零交易量的窗口
        """
        if 'volume' not in df.columns:
            return []
        
        windows = []
        current_window_start = None
        current_window_length = 0
        
        for idx, row in df.iterrows():
            if row['volume'] <= self.volume_threshold:
                if current_window_start is None:
                    current_window_start = idx
                current_window_length += 1
            else:
                if current_window_length > window_size:
                    # 记录窗口信息
                    start_timestamp = df.loc[current_window_start, 'timestamp']
                    end_timestamp = df.loc[idx - 1, 'timestamp']
                    
                    windows.append({
                        'start_index': current_window_start,
                        'end_index': idx - 1,
                        'length': current_window_length,
                        'start_timestamp': start_timestamp.isoformat(),
                        'end_timestamp': end_timestamp.isoformat(),
                        'duration_hours': float((end_timestamp - start_timestamp).total_seconds() / 3600)
                    })
                
                current_window_start = None
                current_window_length = 0
        
        # 检查最后一个窗口
        if current_window_length > window_size:
            start_timestamp = df.loc[current_window_start, 'timestamp']
            end_timestamp = df.iloc[-1]['timestamp']
            
            windows.append({
                'start_index': current_window_start,
                'end_index': len(df) - 1,
                'length': current_window_length,
                'start_timestamp': start_timestamp.isoformat(),
                'end_timestamp': end_timestamp.isoformat(),
                'duration_hours': float((end_timestamp - start_timestamp).total_seconds() / 3600)
            })
        
        return windows
    
    def _detect_price_anomalies(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        检测价格异常模式
        """
        anomalies = []
        
        if 'close' not in df.columns or len(df) < 10:
            return anomalies
        
        # 检测价格突然冻结（相同价格持续很长时间）
        price_freeze = self._detect_price_freeze(df)
        if price_freeze:
            anomalies.append(price_freeze)
        
        # 检测不自然的价格重复模式
        repetitive_patterns = self._detect_repetitive_patterns(df)
        anomalies.extend(repetitive_patterns)
        
        return anomalies
    
    def _detect_volume_anomalies(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        检测交易量异常模式
        """
        anomalies = []
        
        if 'volume' not in df.columns or len(df) < 10:
            return anomalies
        
        # 检测不自然的交易量模式
        volume_patterns = self._detect_volume_patterns(df)
        anomalies.extend(volume_patterns)
        
        # 检测异常高的交易量峰值
        volume_spikes = self._detect_volume_spikes(df)
        anomalies.extend(volume_spikes)
        
        return anomalies
    
    def _detect_price_freeze(self, df: pd.DataFrame, min_consecutive: int = 20) -> Optional[Dict[str, Any]]:
        """
        检测价格冻结（长时间价格不变）
        """
        if 'close' not in df.columns:
            return None
        
        # 计算连续相同收盘价的长度
        df['price_change'] = (df['close'] != df['close'].shift(1)).astype(int)
        df['price_group'] = df['price_change'].cumsum()
        
        # 计算每个价格组的大小
        price_group_sizes = df.groupby('price_group').size()
        
        # 查找异常大的价格组
        large_groups = price_group_sizes[price_group_sizes >= min_consecutive]
        
        if len(large_groups) > 0:
            largest_group = large_groups.max()
            
            # 找到最大组的起始和结束索引
            group_idx = large_groups.idxmax()
            group_data = df[df['price_group'] == group_idx]
            
            return {
                'type': 'price_freeze',
                'consecutive_count': int(largest_group),
                'price': float(group_data['close'].iloc[0]),
                'start_timestamp': group_data['timestamp'].iloc[0].isoformat(),
                'end_timestamp': group_data['timestamp'].iloc[-1].isoformat(),
                'severity': 'critical' if largest_group > 50 else 'warning'
            }
        
        return None
    
    def _detect_repetitive_patterns(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        检测不自然的重复价格模式
        """
        patterns = []
        
        if 'close' not in df.columns or len(df) < 20:
            return patterns
        
        # 检测价格重复序列
        for window_size in [5, 10, 20]:
            if len(df) > window_size * 2:
                # 检查是否存在重复的价格序列
                has_repetitive_patterns = self._check_repetitive_sequences(df['close'].values, window_size)
                
                if has_repetitive_patterns:
                    patterns.append({
                        'type': 'repetitive_price_pattern',
                        'window_size': window_size,
                        'severity': 'warning'
                    })
                    break  # 只报告一个模式
        
        return patterns
    
    def _detect_volume_patterns(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        检测不自然的交易量模式
        """
        patterns = []
        
        if 'volume' not in df.columns or len(df) < 10:
            return patterns
        
        # 检测交易量的一致性（不自然的均匀分布）
        volume_std = df['volume'].std()
        volume_mean = df['volume'].mean()
        
        # 计算变异系数
        if volume_mean > 0:
            cv = volume_std / volume_mean
            
            # 如果变异系数非常低，可能表明交易量被人为控制
            if cv < 0.1:
                patterns.append({
                    'type': 'uniform_volume',
                    'cv': float(cv),
                    'mean_volume': float(volume_mean),
                    'std_volume': float(volume_std),
                    'severity': 'warning'
                })
        
        # 检测交易量的重复性
        volume_values = df['volume'].values
        
        # 检查是否有很多重复的交易量值
        value_counts = pd.Series(volume_values).value_counts()
        top_value_count = value_counts.iloc[0] if not value_counts.empty else 0
        
        if len(value_counts) > 0:
            repetition_ratio = top_value_count / len(df)
            
            if repetition_ratio > 0.3:  # 超过30%的数据点使用相同的交易量
                patterns.append({
                    'type': 'repetitive_volume',
                    'repetition_ratio': float(repetition_ratio * 100),
                    'most_common_volume': float(value_counts.index[0]),
                    'count': int(top_value_count),
                    'severity': 'warning'
                })
        
        return patterns
    
    def _detect_volume_spikes(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        检测异常高的交易量峰值
        """
        spikes = []
        
        if 'volume' not in df.columns or len(df) < 20:
            return spikes
        
        # 计算交易量的移动平均和标准差
        volume_ma = df['volume'].rolling(window=20).mean()
        volume_std = df['volume'].rolling(window=20).std()
        
        # 检测异常峰值（超过5个标准差）
        spike_mask = df['volume'] > volume_ma + 5 * volume_std
        spike_data = df[spike_mask]
        
        for idx, row in spike_data.iterrows():
            # 计算峰值倍数
            if volume_ma.loc[idx] > 0:
                multiple = row['volume'] / volume_ma.loc[idx]
                
                if multiple > 10:  # 超过平均值的10倍
                    spikes.append({
                        'type': 'volume_spike',
                        'timestamp': row['timestamp'].isoformat(),
                        'volume': float(row['volume']),
                        'volume_ma': float(volume_ma.loc[idx]),
                        'multiple': float(multiple),
                        'severity': 'critical' if multiple > 50 else 'warning'
                    })
        
        return spikes
    
    def _check_distribution_naturalness(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        检查数据分布的自然性
        """
        issues = []
        
        # 检查价格的小数位分布
        price_columns = ['open', 'high', 'low', 'close']
        for col in price_columns:
            if col in df.columns:
                decimal_dist = self._analyze_decimal_distribution(df[col])
                if not decimal_dist['natural']:
                    issues.append({
                        'type': 'unnatural_decimal_distribution',
                        'column': col,
                        'entropy': float(decimal_dist['entropy']),
                        'severity': 'warning'
                    })
        
        return issues
    
    def _analyze_decimal_distribution(self, price_series: pd.Series) -> Dict[str, Any]:
        """
        分析价格小数位分布的自然性
        """
        # 提取价格的小数部分的最后一位
        last_digits = []
        
        for price in price_series:
            if pd.notna(price) and price != 0:
                # 获取价格的字符串表示
                price_str = str(price)
                if '.' in price_str:
                    decimal_part = price_str.split('.')[1]
                    if decimal_part:
                        # 取最后一位小数
                        last_digit = decimal_part[-1] if decimal_part else '0'
                        last_digits.append(last_digit)
                else:
                    last_digits.append('0')
        
        if not last_digits:
            return {'natural': True}
        
        # 计算数字分布
        digit_counts = pd.Series(last_digits).value_counts().sort_index()
        
        # 计算香农熵
        total = len(last_digits)
        probabilities = digit_counts / total
        entropy = -np.sum(probabilities * np.log2(probabilities + 1e-10))
        
        # 理想的均匀分布熵约为3.32 (log2(10))
        # 如果熵太低，表明分布不均匀，可能是人为生成的数据
        is_natural = entropy > 2.5
        
        return {
            'natural': is_natural,
            'entropy': entropy,
            'distribution': digit_counts.to_dict()
        }
    
    def _check_repetitive_sequences(self, data: np.ndarray, window_size: int) -> bool:
        """
        检查数据中是否存在重复的序列
        """
        if len(data) < window_size * 2:
            return False
        
        # 创建序列哈希表
        sequences = {}
        
        # 遍历所有可能的窗口
        for i in range(len(data) - window_size + 1):
            # 提取窗口序列
            window = tuple(data[i:i+window_size])
            
            # 如果序列已经存在，检查它们是否不重叠
            if window in sequences:
                for start_idx in sequences[window]:
                    if abs(i - start_idx) >= window_size:
                        return True
            else:
                sequences[window] = []
            
            sequences[window].append(i)
        
        return False