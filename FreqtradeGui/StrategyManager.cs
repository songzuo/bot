using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using Newtonsoft.Json;
using ClaudeAPIManager.Models;

namespace FreqtradeManager.Strategies
{
    /// <summary>
    /// 策略管理器类，负责策略的增删改查
    /// </summary>
    public class StrategyManager
    {
        // 策略目录路径
        private readonly string _strategiesDirectory;
        
        // 策略配置文件路径
        private readonly string _strategiesConfigPath;

        /// <summary>
        /// 构造函数
        /// </summary>
        public StrategyManager()
        {
            // 获取用户数据目录
            string userDataPath = Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData);
            string appDirectory = Path.Combine(userDataPath, "FreqtradeManager");
            
            // 创建目录（如果不存在）
            if (!Directory.Exists(appDirectory))
            {
                Directory.CreateDirectory(appDirectory);
            }
            
            // 设置策略目录路径
            _strategiesDirectory = Path.Combine(appDirectory, "strategies");
            if (!Directory.Exists(_strategiesDirectory))
            {
                Directory.CreateDirectory(_strategiesDirectory);
            }
            
            // 设置策略配置文件路径
            _strategiesConfigPath = Path.Combine(appDirectory, "strategies.json");
        }

        /// <summary>
        /// 获取所有策略
        /// </summary>
        /// <returns>策略列表</returns>
        public List<StrategyInfo> GetAllStrategies()
        {
            try
            {
                // 如果策略配置文件不存在，创建默认配置
                if (!File.Exists(_strategiesConfigPath))
                {
                    return CreateDefaultStrategies();
                }

                // 读取策略配置文件内容
                string json = File.ReadAllText(_strategiesConfigPath);
                
                // 反序列化为策略列表
                var strategies = JsonConvert.DeserializeObject<List<StrategyInfo>>(json);
                
                // 如果反序列化失败，返回默认配置
                return strategies ?? CreateDefaultStrategies();
            }
            catch (Exception)
            {
                // 如果读取或解析失败，返回默认配置
                return CreateDefaultStrategies();
            }
        }

        /// <summary>
        /// 保存策略列表到配置文件
        /// </summary>
        /// <param name="strategies">策略列表</param>
        public void SaveStrategies(List<StrategyInfo> strategies)
        {
            try
            {
                // 序列化为JSON格式
                string json = JsonConvert.SerializeObject(strategies, Formatting.Indented);
                
                // 写入策略配置文件
                File.WriteAllText(_strategiesConfigPath, json);
            }
            catch (Exception ex)
            {
                // 记录错误日志（在实际应用中应该使用日志框架）
                System.Diagnostics.Debug.WriteLine($"保存策略时出错: {ex.Message}");
            }
        }

        /// <summary>
        /// 创建默认策略配置
        /// </summary>
        /// <returns>默认策略列表</returns>
        private List<StrategyInfo> CreateDefaultStrategies()
        {
            var strategies = new List<StrategyInfo>();
            
            // 添加默认策略
            strategies.Add(new StrategyInfo
            {
                Name = "SimpleStrategy",
                Description = "简单的交易策略示例",
                FilePath = Path.Combine(_strategiesDirectory, "SimpleStrategy.py"),
                IsActive = true,
                TradingMode = TradingMode.Spot,
                Leverage = 1.0,
                CreatedAt = DateTime.Now,
                UpdatedAt = DateTime.Now
            });
            
            strategies.Add(new StrategyInfo
            {
                Name = "AdvancedStrategy",
                Description = "高级交易策略示例",
                FilePath = Path.Combine(_strategiesDirectory, "AdvancedStrategy.py"),
                IsActive = false,
                TradingMode = TradingMode.Futures,
                Leverage = 10.0,
                CreatedAt = DateTime.Now,
                UpdatedAt = DateTime.Now
            });
            
            return strategies;
        }

        /// <summary>
        /// 添加新策略
        /// </summary>
        /// <param name="strategy">策略信息</param>
        public void AddStrategy(StrategyInfo strategy)
        {
            var strategies = GetAllStrategies();
            strategies.Add(strategy);
            SaveStrategies(strategies);
        }

        /// <summary>
        /// 删除策略
        /// </summary>
        /// <param name="strategyName">策略名称</param>
        public void DeleteStrategy(string strategyName)
        {
            var strategies = GetAllStrategies();
            var strategy = strategies.FirstOrDefault(s => s.Name == strategyName);
            if (strategy != null)
            {
                strategies.Remove(strategy);
                SaveStrategies(strategies);
                
                // 删除策略文件（如果存在）
                if (File.Exists(strategy.FilePath))
                {
                    try
                    {
                        File.Delete(strategy.FilePath);
                    }
                    catch (Exception ex)
                    {
                        System.Diagnostics.Debug.WriteLine($"删除策略文件时出错: {ex.Message}");
                    }
                }
            }
        }

        /// <summary>
        /// 启用策略
        /// </summary>
        /// <param name="strategyName">策略名称</param>
        public void EnableStrategy(string strategyName)
        {
            var strategies = GetAllStrategies();
            var strategy = strategies.FirstOrDefault(s => s.Name == strategyName);
            if (strategy != null)
            {
                strategy.IsActive = true;
                strategy.UpdatedAt = DateTime.Now;
                SaveStrategies(strategies);
            }
        }

        /// <summary>
        /// 禁用策略
        /// </summary>
        /// <param name="strategyName">策略名称</param>
        public void DisableStrategy(string strategyName)
        {
            var strategies = GetAllStrategies();
            var strategy = strategies.FirstOrDefault(s => s.Name == strategyName);
            if (strategy != null)
            {
                strategy.IsActive = false;
                strategy.UpdatedAt = DateTime.Now;
                SaveStrategies(strategies);
            }
        }

        /// <summary>
        /// 更新策略
        /// </summary>
        /// <param name="strategy">策略信息</param>
        public void UpdateStrategy(StrategyInfo strategy)
        {
            var strategies = GetAllStrategies();
            var existingStrategy = strategies.FirstOrDefault(s => s.Name == strategy.Name);
            if (existingStrategy != null)
            {
                existingStrategy.Description = strategy.Description;
                existingStrategy.FilePath = strategy.FilePath;
                existingStrategy.IsActive = strategy.IsActive;
                existingStrategy.TradingMode = strategy.TradingMode;
                existingStrategy.Leverage = strategy.Leverage;
                existingStrategy.UpdatedAt = DateTime.Now;
                SaveStrategies(strategies);
            }
        }

        /// <summary>
        /// 获取激活的策略
        /// </summary>
        /// <returns>激活的策略列表</returns>
        public List<StrategyInfo> GetActiveStrategies()
        {
            return GetAllStrategies().Where(s => s.IsActive).ToList();
        }

        /// <summary>
        /// 获取策略信息
        /// </summary>
        /// <param name="strategyName">策略名称</param>
        /// <returns>策略信息，如果未找到则返回null</returns>
        public StrategyInfo GetStrategy(string strategyName)
        {
            return GetAllStrategies().FirstOrDefault(s => s.Name == strategyName);
        }
    }

    /// <summary>
    /// 策略信息类
    /// </summary>
    public class StrategyInfo
    {
        /// <summary>
        /// 策略名称
        /// </summary>
        public string Name { get; set; }

        /// <summary>
        /// 策略描述
        /// </summary>
        public string Description { get; set; }

        /// <summary>
        /// 策略文件路径
        /// </summary>
        public string FilePath { get; set; }

        /// <summary>
        /// 是否激活
        /// </summary>
        public bool IsActive { get; set; }

        /// <summary>
        /// 交易模式
        /// </summary>
        public TradingMode TradingMode { get; set; }

        /// <summary>
        /// 杠杆倍数
        /// </summary>
        public double Leverage { get; set; }

        /// <summary>
        /// 创建时间
        /// </summary>
        public DateTime CreatedAt { get; set; }

        /// <summary>
        /// 更新时间
        /// </summary>
        public DateTime UpdatedAt { get; set; }

        /// <summary>
        /// 构造函数
        /// </summary>
        public StrategyInfo()
        {
            Name = "";
            Description = "";
            FilePath = "";
            IsActive = false;
            TradingMode = TradingMode.Spot;
            Leverage = 1.0;
            CreatedAt = DateTime.Now;
            UpdatedAt = DateTime.Now;
        }

        /// <summary>
        /// 构造函数
        /// </summary>
        /// <param name="name">策略名称</param>
        /// <param name="description">策略描述</param>
        /// <param name="filePath">策略文件路径</param>
        /// <param name="isActive">是否激活</param>
        /// <param name="tradingMode">交易模式</param>
        /// <param name="leverage">杠杆倍数</param>
        public StrategyInfo(string name, string description, string filePath, bool isActive, TradingMode tradingMode, double leverage)
        {
            Name = name;
            Description = description;
            FilePath = filePath;
            IsActive = isActive;
            TradingMode = tradingMode;
            Leverage = leverage;
            CreatedAt = DateTime.Now;
            UpdatedAt = DateTime.Now;
        }
    }

    /// <summary>
    /// 交易模式枚举
    /// </summary>
    public enum TradingMode
    {
        /// <summary>
        /// 现货交易
        /// </summary>
        Spot,

        /// <summary>
        /// 合约交易
        /// </summary>
        Futures,

        /// <summary>
        /// 杠杆交易
        /// </summary>
        Margin
    }
}