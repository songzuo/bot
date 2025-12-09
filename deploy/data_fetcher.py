"""
数据获取模块
负责从多个外部API获取市场数据并进行解析处理
"""

import time
import requests
import urllib3
import logging
import numpy as np
from typing import Dict, Optional, List
from datetime import datetime, timedelta

# 禁用SSL警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = logging.getLogger(__name__)


class DataFetcher:
    """多源数据获取器 - 聚合多个数据源"""

    def __init__(self):
        # 数据源配置
        self.data_sources = [
            {
                'name': 'CoinGecko',
                'url': 'https://api.coingecko.com/api/v3/simple/price',
                'params': 'ids=bitcoin,ethereum,binancecoin,ripple,cardano,solana,dogecoin,avalanche-2,polkadot,chainlink,litecoin,uniswap,stellar,cosmos,filecoin,monero,ethereum-classic,algorand,vechain,hedera,neo,theta,elrond,decentraland,siacoin,zcash,tron,iota,aave,compound,pancakeswap,Maker,dai,usd-coin,wrapped-bitcoin,terra-luna,gala,axie-infinity,sandbox,decentraland,the-sandbox,immutable-x,arbitrum,optimism,loopring,curve,yearn-finance,sushi,ren,0x,basic-attention-token,enjin-coin,flow,huobi-token,kucoin-token,okb,ftx-token&vs_currencies=usd&include_24hr_change=true&include_24hr_vol=true&include_market_cap=true',
                'timeout': 30,  # 增加超时时间
                'verify_ssl': False
            },
            {
                'name': 'CoinCap',
                'url': 'https://api.coincap.io/v2/assets',
                'params': 'ids=bitcoin,ethereum,binance-coin,ripple,cardano,solana,dogecoin,avalanche-2,polkadot,chainlink,litecoin,uniswap,stellar,cosmos,filecoin,monero,ethereum-classic,algorand,vechain,hedera,neo,theta,elrond,decentraland,siacoin,zcash,tron,iota,aave,compound,pancakeswap,Maker,dai,usd-coin,wrapped-bitcoin,terra-luna,gala,axie-infinity,sandbox,decentraland,the-sandbox,immutable-x,arbitrum,optimism,loopring,curve,yearn-finance,sushi,ren,0x,basic-attention-token,enjin-coin,flow,huobi-token,kucoin-token,okb,ftx-token',
                'timeout': 30,
                'verify_ssl': False
            },
            {
                'name': 'CryptoCompare',
                'url': 'https://min-api.cryptocompare.com/data/pricemultifull',
                'params': 'fsyms=BTC,ETH,BNB,XRP,ADA,SOL,DOGE,AVAX,DOT,LINK,LTC,UNI,XLM,ATOM,FIL,XMR,ETC,ALGO,VET,HTA,NEO,THETA,ELROND,MANA,SC,ZEC,TRX,IOTA,AAVE,COMP,CAKE,MKR,DAI,USDC,WBTC,LUNA,GALA,AXS,SAND,MANA,TheSandbox,IMX,ARB,OP,LRC,CRV,YFI,SUSHI,REN,ZRX,BAT,ENJ,FLOW,HT,KCS,OKB,FTT&tsyms=USD',
                'timeout': 30,
                'verify_ssl': False,
                'headers': {}
            },
            # 添加新数据源：Binance
            {
                'name': 'Binance',
                'url': 'https://api.binance.com/api/v3/ticker/24hr',
                'params': '',
                'timeout': 20,
                'verify_ssl': True
            },
            {
                'name': 'OKX',
                'url': 'https://www.okx.com/api/v5/market/tickers',
                'params': 'instType=SPOT',
                'timeout': 20,
                'verify_ssl': True
            },
            {
                'name': 'Huobi',
                'url': 'https://api.huobi.pro/market/tickers',
                'params': '',
                'timeout': 20,
                'verify_ssl': True
            }
        ]

        self._load_external_keys()
        try:
            self._bootstrap_price_mapping()
        except Exception:
            pass

        # 交易对映射
        self.symbol_mapping = {
            # 主流币种
            'bitcoin': 'BTC/USDT',
            'ethereum': 'ETH/USDT',
            'binancecoin': 'BNB/USDT',
            'binance-coin': 'BNB/USDT',
            'ripple': 'XRP/USDT',
            'cardano': 'ADA/USDT',
            'solana': 'SOL/USDT',
            'dogecoin': 'DOGE/USDT',
            'avalanche-2': 'AVAX/USDT',
            'avalanche': 'AVAX/USDT',
            'polkadot': 'DOT/USDT',
            'chainlink': 'LINK/USDT',
            'litecoin': 'LTC/USDT',
            'uniswap': 'UNI/USDT',
            'stellar': 'XLM/USDT',
            'cosmos': 'ATOM/USDT',
            # 平台币和DeFi
            'filecoin': 'FIL/USDT',
            'monero': 'XMR/USDT',
            'ethereum-classic': 'ETC/USDT',
            'algorand': 'ALGO/USDT',
            'vechain': 'VET/USDT',
            'hedera': 'HTA/USDT',
            'neo': 'NEO/USDT',
            'theta': 'THETA/USDT',
            'elrond': 'EGLD/USDT',
            'decentraland': 'MANA/USDT',
            'siacoin': 'SC/USDT',
            'zcash': 'ZEC/USDT',
            'tron': 'TRX/USDT',
            'iota': 'IOTA/USDT',
            # DeFi代币
            'aave': 'AAVE/USDT',
            'compound': 'COMP/USDT',
            'pancakeswap': 'CAKE/USDT',
            'Maker': 'MKR/USDT',
            'dai': 'DAI/USDT',
            'usd-coin': 'USDC/USDT',
            'wrapped-bitcoin': 'WBTC/USDT',
            'terra-luna': 'LUNA/USDT',
            # GameFi和元宇宙
            'gala': 'GALA/USDT',
            'axie-infinity': 'AXS/USDT',
            'sandbox': 'SAND/USDT',
            'the-sandbox': 'SAND/USDT',
            'immutable-x': 'IMX/USDT',
            # Layer 2扩容方案
            'arbitrum': 'ARB/USDT',
            'optimism': 'OP/USDT',
            'loopring': 'LRC/USDT',
            'curve': 'CRV/USDT',
            # 其他DeFi
            'yearn-finance': 'YFI/USDT',
            'sushi': 'SUSHI/USDT',
            'ren': 'REN/USDT',
            '0x': 'ZRX/USDT',
            'basic-attention-token': 'BAT/USDT',
            'enjin-coin': 'ENJ/USDT',
            'flow': 'FLOW/USDT',
            # 交易所代币
            'huobi-token': 'HT/USDT',
            'kucoin-token': 'KCS/USDT',
            'okb': 'OKB/USDT',
            'ftx-token': 'FTT/USDT'
        }

        # 价格映射
        self.price_mapping = {
            # 主流币种
            'BTC': 'bitcoin',
            'ETH': 'ethereum',
            'BNB': 'binancecoin',
            'XRP': 'ripple',
            'ADA': 'cardano',
            'SOL': 'solana',
            'DOGE': 'dogecoin',
            'AVAX': 'avalanche-2',
            'DOT': 'polkadot',
            'LINK': 'chainlink',
            'LTC': 'litecoin',
            'UNI': 'uniswap',
            'XLM': 'stellar',
            'ATOM': 'cosmos',
            # 平台币和DeFi
            'FIL': 'filecoin',
            'XMR': 'monero',
            'ETC': 'ethereum-classic',
            'ALGO': 'algorand',
            'VET': 'vechain',
            'HTA': 'hedera',
            'NEO': 'neo',
            'THETA': 'theta',
            'EGLD': 'elrond',
            'MANA': 'decentraland',
            'SC': 'siacoin',
            'ZEC': 'zcash',
            'TRX': 'tron',
            'IOTA': 'iota',
            # DeFi代币
            'AAVE': 'aave',
            'COMP': 'compound',
            'CAKE': 'pancakeswap',
            'MKR': 'Maker',
            'DAI': 'dai',
            'USDC': 'usd-coin',
            'WBTC': 'wrapped-bitcoin',
            'LUNA': 'terra-luna',
            # GameFi和元宇宙
            'GALA': 'gala',
            'AXS': 'axie-infinity',
            'SAND': 'sandbox',
            'IMX': 'immutable-x',
            # Layer 2扩容方案
            'ARB': 'arbitrum',
            'OP': 'optimism',
            'LRC': 'loopring',
            'CRV': 'curve',
            # 其他DeFi
            'YFI': 'yearn-finance',
            'SUSHI': 'sushi',
            'REN': 'ren',
            'ZRX': '0x',
            'BAT': 'basic-attention-token',
            'ENJ': 'enjin-coin',
            'FLOW': 'flow',
            # 交易所代币
            'HT': 'huobi-token',
            'KCS': 'kucoin-token',
            'OKB': 'okb',
            'FTT': 'ftx-token'
            ,
            'BCH': 'bitcoin-cash',
            'MATIC': 'polygon',
            'ICP': 'internet-computer',
            'ONT': 'ontology',
            'QTUM': 'qtum',
            'NKN': 'nkn',
            'CELR': 'celer-network',
            'KAVA': 'kava',
            'APT': 'aptos',
            'SEI': 'sei',
            'STRK': 'starknet',
            'SUI': 'sui',
            'INJ': 'injective',
            'PYTH': 'pyth-network',
            'PENDLE': 'pendle'
        }

    def fetch_all_sources(self) -> Optional[Dict]:
        """
        从所有数据源获取数据 - 增强版，添加重试机制和连接优化
        返回: 聚合后的市场数据字典
        """
        real_data = {}
        successful_sources = 0
        max_retries_per_source = 3  # 每个数据源最多重试3次
        try:
            import os as _os
            cmc_key = _os.environ.get('CMC_API_KEY') or _os.environ.get('COINMARKETCAP_API_KEY')
            if not cmc_key:
                for s in self.data_sources:
                    if s.get('name') == 'CoinMarketCap':
                        h = s.get('headers') or {}
                        cmc_key = h.get('X-CMC_PRO_API_KEY')
                        break
            if cmc_key:
                primary = self._fetch_coinmarketcap_primary(cmc_key)
                if primary:
                    real_data.update(primary)
                    successful_sources += 1
        except Exception:
            pass

        try:
            core_symbols = list(self.price_mapping.keys())
            domestic = self.fetch_domestic_aggregated_quotes(core_symbols)
            if domestic:
                real_data.update(domestic)
                successful_sources += 1
        except Exception:
            pass
        
        for source in self.data_sources:
            logger.info(f"尝试从 {source['name']} 获取数据...")
            
            # 对每个数据源进行多次重试
            for attempt in range(max_retries_per_source):
                try:
                    # 等待一段时间再重试，避免频繁请求
                    if attempt > 0:
                        wait_time = 2 * (attempt + 1)
                        logger.info(f"第 {attempt + 1}/{max_retries_per_source} 次尝试，等待 {wait_time} 秒...")
                        time.sleep(wait_time)
                    
                    data = self._fetch_from_source(source)
                    if data:
                        real_data.update(data)
                        logger.info(f"✅ 从 {source['name']} 获取到 {len(data)} 个交易对数据")
                        successful_sources += 1
                        break  # 成功后跳出重试循环
                    else:
                        logger.warning(f"数据源 {source['name']} 没有返回有效数据 (尝试 {attempt + 1}/{max_retries_per_source})")
                except Exception as e:
                    logger.warning(f"数据源 {source['name']} 请求失败: {str(e)} (尝试 {attempt + 1}/{max_retries_per_source})")
                    
                    # 如果是最后一次尝试，仍然失败，记录更详细的错误信息
                    if attempt == max_retries_per_source - 1:
                        logger.error(f"⚠️ {source['name']} 所有尝试均失败，请检查网络连接或API配置")
                    continue

        if real_data:
            logger.info(f"✅ 成功从 {successful_sources} 个数据源获取数据，总共 {len(real_data)} 个交易对")
            return real_data
        else:
            logger.error("❌ 所有数据源均未返回有效数据，请检查网络连接或API状态")
            return None

    def fetch_cmc_quotes(self, symbols: List[str]) -> Optional[Dict]:
        try:
            import os as _os
            import requests as _rq
            key = _os.environ.get('CMC_API_KEY') or _os.environ.get('COINMARKETCAP_API_KEY')
            # 尝试从已配置的数据源中读取密钥
            if not key:
                for s in self.data_sources:
                    if s.get('name') == 'CoinMarketCap':
                        h = s.get('headers') or {}
                        key = h.get('X-CMC_PRO_API_KEY')
                        break
            if not key:
                return None
            # 统一符号大写，并构造请求
            syms = ','.join(sorted(set([sym.upper() for sym in symbols])))
            url = f'https://pro-api.coinmarketcap.com/v1/cryptocurrency/quotes/latest?symbol={syms}&convert=USD'
            headers = {'X-CMC_PRO_API_KEY': key, 'Accepts': 'application/json'}
            resp = _rq.get(url, headers=headers, timeout=12)
            if resp.status_code != 200:
                return None
            data = resp.json()
            out = {}
            quotes = data.get('data') or {}
            for sym, payload in quotes.items():
                q = payload.get('quote', {}).get('USD', {})
                price = float(q.get('price') or 0.0)
                if price > 0:
                    out[f'{sym}/USDT'] = {
                        'price': price,
                        'change_24h': float(q.get('percent_change_24h') or 0.0) / 100.0,
                        'volume_24h': float(q.get('volume_24h') or 0.0),
                        'market_cap': float(q.get('market_cap') or 0.0),
                        'timestamp': time.time(),
                    }
            return out or None
        except Exception:
            return None

    def fetch_jinse_quotes(self, symbols: List[str]) -> Optional[Dict]:
        try:
            import requests as _rq
            import re as _re
            headers = {
                'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.0 Mobile/15E148 Safari/604.1',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.9,en-US;q=0.8',
                'Referer': 'https://m.jinse.cn/',
                'Connection': 'keep-alive',
            }
            out: Dict[str, Dict] = {}
            for s in symbols:
                t = s.upper()
                slug = self.price_mapping.get(t) or t.lower()
                url = f'https://m.jinse.cn/coin/search?coin={slug}&space=tencent'
                try:
                    resp = _rq.get(url, headers=headers, timeout=8)
                    if resp.status_code != 200:
                        continue
                    text = resp.text
                    price = self._extract_usd_price(text)
                    if price > 0:
                        out[f'{t}/USDT'] = {
                            'price': price,
                            'timestamp': time.time(),
                        }
                except Exception:
                    continue
            return out or None
        except Exception:
            return None

    def fetch_feixiaohao_quotes(self, symbols: List[str]) -> Optional[Dict]:
        try:
            import requests as _rq
            import re as _re
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.9,en-US;q=0.8',
                'Referer': 'https://www.feixiaohao.com/',
                'Connection': 'keep-alive',
            }
            out: Dict[str, Dict] = {}
            for s in symbols:
                t = s.upper()
                slug = self.price_mapping.get(t) or t.lower()
                url = f'https://www.feixiaohao.com/currencies/{slug}/'
                try:
                    resp = _rq.get(url, headers=headers, timeout=10)
                    if resp.status_code != 200:
                        continue
                    text = resp.text
                    price = self._extract_usd_price(text)
                    if price > 0:
                        out[f'{t}/USDT'] = {
                            'price': price,
                            'timestamp': time.time(),
                        }
                except Exception:
                    continue
            return out or None
        except Exception:
            return None

    def fetch_investing_cn_quotes(self, symbols: List[str]) -> Optional[Dict]:
        try:
            import requests as _rq
            import re as _re
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            }
            out: Dict[str, Dict] = {}
            for s in symbols:
                base = s.upper()
                slug = self.price_mapping.get(base) or base.lower()
                url = f'https://cn.investing.com/crypto/{slug}/{slug}-usd'
                try:
                    resp = _rq.get(url, headers=headers, timeout=10)
                    if resp.status_code != 200:
                        continue
                    text = resp.text
                    price = self._extract_usd_price(text)
                    if price > 0:
                        out[f'{base}/USDT'] = {'price': price, 'timestamp': time.time()}
                except Exception:
                    continue
            return out or None
        except Exception:
            return None

    def fetch_sina_blockchain_quotes(self, symbols: List[str]) -> Optional[Dict]:
        try:
            import requests as _rq
            import re as _re
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            }
            url = 'https://finance.sina.com.cn/blockchain/hq.shtml'
            try:
                resp = _rq.get(url, headers=headers, timeout=10)
            except Exception:
                return None
            if resp.status_code != 200:
                return None
            text = resp.text
            out: Dict[str, Dict] = {}
            for s in symbols:
                base = s.upper()
                price = self._extract_usd_price(text)
                if price > 0:
                    out[f'{base}/USDT'] = {'price': price, 'timestamp': time.time()}
            return out or None
        except Exception:
            return None

    def fetch_528btc_quotes(self, symbols: List[str]) -> Optional[Dict]:
        try:
            import requests as _rq
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            }
            out: Dict[str, Dict] = {}
            for s in symbols:
                t = s.upper()
                slug = self.price_mapping.get(t) or t.lower()
                url = f'https://www.528btc.com/coin/{slug}/'
                try:
                    resp = _rq.get(url, headers=headers, timeout=10)
                    if resp.status_code != 200:
                        continue
                    price = self._extract_usd_price(resp.text)
                    if price > 0:
                        out[f'{t}/USDT'] = {'price': price, 'timestamp': time.time()}
                except Exception:
                    continue
            return out or None
        except Exception:
            return None

    def _consensus_usd_price(self, values: List[float]) -> float:
        try:
            vals = [v for v in values if isinstance(v, (int, float)) and v > 0]
            if not vals:
                return 0.0
            vals.sort()
            mid = len(vals) // 2
            median = vals[mid] if len(vals) % 2 == 1 else (vals[mid - 1] + vals[mid]) / 2.0
            filtered = [v for v in vals if abs(v - median) / median <= 0.15]
            if not filtered:
                filtered = vals
            return sum(filtered) / len(filtered)
        except Exception:
            return 0.0

    def fetch_domestic_aggregated_quotes(self, symbols: List[str]) -> Optional[Dict]:
        try:
            out: Dict[str, Dict] = {}
            j = self.fetch_jinse_quotes(symbols) or {}
            f = self.fetch_feixiaohao_quotes(symbols) or {}
            i = self.fetch_investing_cn_quotes(symbols) or {}
            w = self.fetch_528btc_quotes(symbols) or {}
            s = self.fetch_sina_blockchain_quotes(symbols) or {}
            for sym in symbols:
                key = f'{sym.upper()}/USDT'
                candidates = []
                for src in (j, f, i, w, s):
                    if key in src:
                        try:
                            candidates.append(float(src[key].get('price') or 0.0))
                        except Exception:
                            continue
                cp = self._consensus_usd_price(candidates)
                if cp > 0:
                    out[key] = {'price': cp, 'timestamp': time.time()}
            return out or None
        except Exception:
            return None

    def _extract_usd_price(self, text: str) -> float:
        try:
            import re
            pats = [
                r'"price"\s*:\s*([0-9]+(?:\.[0-9]+)?)',
                r'(?:\$|USD)[^0-9]*([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]+)?)',
                r'"last"\s*:\s*"?([0-9]+(?:\.[0-9]+)?)',
                r'data-last\s*=\s*"([0-9]+(?:\.[0-9]+)?)"',
                r'(?:最新价格|当前价格)[^0-9]*([0-9]+(?:\.[0-9]+)?)'
            ]
            for p in pats:
                m = re.search(p, text, flags=re.IGNORECASE)
                if m:
                    v = m.group(1).replace(',', '')
                    try:
                        return float(v)
                    except Exception:
                        continue
            return 0.0
        except Exception:
            return 0.0

    def _fetch_coinmarketcap_primary(self, cmc_key: str) -> Optional[Dict]:
        try:
            import requests as _rq
            url = 'https://pro-api.coinmarketcap.com/v1/cryptocurrency/listings/latest?limit=200&convert=USD'
            headers = {'X-CMC_PRO_API_KEY': cmc_key}
            resp = _rq.get(url, headers=headers, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                return self._parse_coinmarketcap_data(data)
            return None
        except Exception:
            return None

    def _fetch_from_source(self, source_config: dict) -> Optional[Dict]:
        """
        从单个数据源获取数据 - 增强版，优化HTTP请求配置
        """
        try:
            # 配置更强大的Session
            session = requests.Session()
            
            # 配置连接池，减少连接建立开销
            session.mount('http://', requests.adapters.HTTPAdapter(pool_connections=10, pool_maxsize=100))
            session.mount('https://', requests.adapters.HTTPAdapter(pool_connections=10, pool_maxsize=100))
            
            # 配置SSL验证
            session.verify = source_config['verify_ssl']
            
            # 增强的请求头，更好地模拟浏览器行为
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
                'Cache-Control': 'no-cache',
                'Pragma': 'no-cache',
                'X-Requested-With': 'XMLHttpRequest'
            }
            if 'headers' in source_config and isinstance(source_config['headers'], dict):
                try:
                    headers.update(source_config['headers'])
                except Exception:
                    pass
            
            # 优化的请求参数
            timeout = source_config['timeout']
            
            url = f"{source_config['url']}?{source_config['params']}"
            logger.debug(f"发送请求到 {source_config['name']}: {url}")
            
            # 添加连接和读取超时
            response = session.get(url, headers=headers, timeout=timeout)
            
            # 检查响应状态
            if response.status_code == 200:
                # 确保响应内容是有效的JSON
                try:
                    data = response.json()
                    if not data:
                        logger.warning(f"从 {source_config['name']} 获取到空数据")
                        return None
                    
                    # 根据不同数据源解析数据
                    if source_config['name'] == 'CoinGecko':
                        return self._parse_coingecko_data(data)
                    elif source_config['name'] == 'CoinCap':
                        return self._parse_coincap_data(data)
                    elif source_config['name'] == 'CryptoCompare':
                        return self._parse_cryptocompare_data(data)
                    elif source_config['name'] == 'Binance':
                        return self._parse_binance_data(data)
                    elif source_config['name'] == 'Kraken':
                        return self._parse_kraken_data(data)
                    elif source_config['name'] == 'OKX':
                        return self._parse_okx_data(data)
                    elif source_config['name'] == 'Huobi':
                        return self._parse_huobi_data(data)
                except ValueError as json_error:
                    logger.error(f"解析 {source_config['name']} 响应时JSON错误: {str(json_error)}")
                    logger.debug(f"响应内容: {response.text[:200]}...")  # 只打印前200个字符
            else:
                logger.warning(f"{source_config['name']} 返回非200状态码: {response.status_code}")
                logger.debug(f"响应内容: {response.text[:200]}...")

        except requests.exceptions.SSLError as ssl_error:
            logger.error(f"与 {source_config['name']} 的SSL连接错误: {str(ssl_error)}")
            # 对于SSL错误，尝试多种解决方案
            try:
                # 方案1: 禁用SSL验证
                logger.info("尝试禁用SSL验证重新连接...")
                # 完全重置会话并禁用SSL验证
                session = requests.Session()
                session.verify = False
                response = session.get(url, headers=headers, timeout=timeout, verify=False)
                if response.status_code == 200:
                    data = response.json()
                    # 根据不同数据源解析数据
                    if source_config['name'] == 'CoinGecko':
                        return self._parse_coingecko_data(data)
                    elif source_config['name'] == 'CoinCap':
                        return self._parse_coincap_data(data)
                    elif source_config['name'] == 'CryptoCompare':
                        return self._parse_cryptocompare_data(data)
                    elif source_config['name'] == 'Binance':
                        return self._parse_binance_data(data)
                    elif source_config['name'] == 'Kraken':
                        return self._parse_kraken_data(data)
            except Exception as e:
                logger.error(f"禁用SSL验证后仍然失败: {str(e)}")
                
            try:
                # 方案2: 使用不同的HTTP适配器配置
                logger.info("尝试使用不同的HTTP适配器配置...")
                session = requests.Session()
                adapter = requests.adapters.HTTPAdapter(pool_connections=5, pool_maxsize=10, max_retries=3)
                session.mount('https://', adapter)
                session.verify = False
                session.timeout = timeout * 2  # 增加超时时间
                response = session.get(url, headers=headers)
                if response.status_code == 200:
                    data = response.json()
                    # 根据不同数据源解析数据
                    if source_config['name'] == 'CoinGecko':
                        return self._parse_coingecko_data(data)
                    elif source_config['name'] == 'CoinCap':
                        return self._parse_coincap_data(data)
                    elif source_config['name'] == 'CryptoCompare':
                        return self._parse_cryptocompare_data(data)
                    elif source_config['name'] == 'Binance':
                        return self._parse_binance_data(data)
                    elif source_config['name'] == 'Kraken':
                        return self._parse_kraken_data(data)
            except Exception as e:
                logger.error(f"使用不同HTTP适配器配置后仍然失败: {str(e)}")
        except requests.exceptions.Timeout as timeout_error:
            logger.error(f"请求 {source_config['name']} 超时: {str(timeout_error)}")
        except requests.exceptions.ConnectionError as conn_error:
            logger.error(f"与 {source_config['name']} 的连接错误: {str(conn_error)}")
        except Exception as e:
            logger.error(f"从 {source_config['name']} 获取数据时发生未预期错误: {str(e)}")

        return None

    def _bootstrap_price_mapping(self):
        inv = {}
        for cid, pair in self.symbol_mapping.items():
            if isinstance(pair, str) and pair.endswith('/USDT'):
                base = pair.split('/')[0].upper()
                inv[base] = cid
        for b, cid in inv.items():
            if b not in self.price_mapping:
                self.price_mapping[b] = cid

    def _load_external_keys(self):
        try:
            import os
            from pathlib import Path
            base_dir = os.environ.get('EXTERNAL_API_KEYS_PATH', r'E:\bot\Crypto')
            p = Path(base_dir)
            if not p.exists() or not p.is_dir():
                return
            cmc_key = None
            cg_key = None
            cc_key = None
            for envf in sorted(p.glob('*.env')):
                try:
                    text = envf.read_text(encoding='utf-8', errors='ignore')
                except Exception:
                    continue
                for line in text.splitlines():
                    if '=' not in line or line.strip().startswith('#'):
                        continue
                    k, v = line.split('=', 1)
                    k = k.strip()
                    v = v.strip()
                    if k in ('CMC_API_KEY', 'COINMARKETCAP_API_KEY') and v:
                        cmc_key = v
                    elif k in ('CG_API_KEY', 'COINGECKO_API_KEY') and v:
                        cg_key = v
                    elif k in ('CRYPTOCOMPARE_API_KEY',) and v:
                        cc_key = v
            for jf in sorted(p.glob('*.json')):
                try:
                    import json
                    data = json.loads(jf.read_text(encoding='utf-8', errors='ignore'))
                except Exception:
                    continue
                cmc_key = cmc_key or data.get('CMC_API_KEY') or data.get('COINMARKETCAP_API_KEY')
                cg_key = cg_key or data.get('CG_API_KEY') or data.get('COINGECKO_API_KEY')
                cc_key = cc_key or data.get('CRYPTOCOMPARE_API_KEY')
            if cc_key:
                for src in self.data_sources:
                    if src.get('name') == 'CryptoCompare':
                        src.setdefault('headers', {})['authorization'] = f'Apikey {cc_key}'
            if cmc_key:
                self.data_sources.append({
                    'name': 'CoinMarketCap',
                    'url': 'https://pro-api.coinmarketcap.com/v1/cryptocurrency/listings/latest',
                    'params': 'limit=200&convert=USD',
                    'timeout': 30,
                    'verify_ssl': True,
                    'headers': {'X-CMC_PRO_API_KEY': cmc_key}
                })
            if cg_key:
                self.data_sources.append({
                    'name': 'CoinGeckoPro',
                    'url': 'https://api.coingecko.com/api/v3/coins/markets',
                    'params': 'vs_currency=usd&order=market_cap_desc&per_page=250&page=1',
                    'timeout': 30,
                    'verify_ssl': True,
                    'headers': {'x-cg-pro-api-key': cg_key}
                })
        except Exception:
            return

    def _parse_coingecko_data(self, data: Dict) -> Dict:
        """
        解析CoinGecko数据
        """
        parsed_data = {}

        for coin_id, coin_data in data.items():
            if coin_id in self.symbol_mapping:
                symbol = self.symbol_mapping[coin_id]
                parsed_data[symbol] = {
                    'price': coin_data.get('usd', 0),
                    'change_24h': coin_data.get('usd_24h_change', 0) / 100 if coin_data.get('usd_24h_change') else 0,
                    'volume_24h': coin_data.get('usd_24h_vol', 0),
                    'market_cap': coin_data.get('usd_market_cap', 0),
                    'timestamp': time.time()
                }

        return parsed_data

    def _parse_coincap_data(self, data: Dict) -> Dict:
        """
        解析CoinCap数据
        """
        parsed_data = {}

        if 'data' in data:
            for asset in data['data']:
                symbol = f"{asset['symbol']}/USDT"
                if symbol in self.symbol_mapping.values():
                    parsed_data[symbol] = {
                        'price': float(asset['priceUsd']),
                        'change_24h': float(asset['changePercent24Hr']) / 100 if asset['changePercent24Hr'] else 0,
                        'volume_24h': float(asset['volumeUsd24Hr']) if asset['volumeUsd24Hr'] else 0,
                        'market_cap': float(asset['marketCapUsd']) if asset['marketCapUsd'] else 0,
                        'timestamp': time.time()
                    }

        return parsed_data

    def _parse_cryptocompare_data(self, data: Dict) -> Dict:
        """
        解析CryptoCompare数据
        """
        parsed_data = {}

        if 'RAW' in data:
            for symbol, symbol_data in data['RAW'].items():
                if 'USD' in symbol_data:
                    usd_data = symbol_data['USD']
                    freqtrade_symbol = f"{symbol}/USDT"
                    if freqtrade_symbol in self.symbol_mapping.values():
                        parsed_data[freqtrade_symbol] = {
                            'price': usd_data.get('PRICE', 0),
                            'change_24h': usd_data.get('CHANGEPCT24HOUR', 0) / 100,
                            'volume_24h': usd_data.get('VOLUME24HOURTO', 0),
                            'high_24h': usd_data.get('HIGH24HOUR', 0),
                            'low_24h': usd_data.get('LOW24HOUR', 0),
                            'open_24h': usd_data.get('OPEN24HOUR', 0),
                            'timestamp': time.time()
                        }

        return parsed_data

    def _parse_coinmarketcap_data(self, data: Dict) -> Dict:
        parsed_data = {}
        try:
            items = data.get('data') or []
            for item in items:
                sym = f"{item.get('symbol')}/USDT"
                quote = item.get('quote', {}).get('USD', {})
                price = float(quote.get('price') or 0.0)
                change = float(quote.get('percent_change_24h') or 0.0) / 100.0
                vol = float(quote.get('volume_24h') or 0.0)
                mcap = float(quote.get('market_cap') or 0.0)
                if price > 0:
                    parsed_data[sym] = {
                        'price': price,
                        'change_24h': change,
                        'volume_24h': vol,
                        'market_cap': mcap,
                        'timestamp': time.time()
                    }
        except Exception:
            pass
        return parsed_data

    def simulate_market_data(self, market_data: Dict, timestamp: float) -> Dict:
        """
        模拟市场数据 - 当真实数据不可用时使用
        """
        simulated_data = {}

        for symbol, data in market_data.items():
            # 智能价格波动（基于真实市场特征）
            base_volatility = 0.001  # 0.1%基础波动
            symbol_volatility = {
                'BTC/USDT': 0.0008,   # BTC较稳定
                'ETH/USDT': 0.0012,   # ETH中等波动
                'BNB/USDT': 0.0015,
                'XRP/USDT': 0.002,    # XRP波动较大
                'ADA/USDT': 0.0018,
                'SOL/USDT': 0.0025,   # SOL波动较大
                'DOGE/USDT': 0.003,    # DOGE波动很大
                'AVAX/USDT': 0.0022
            }

            volatility = symbol_volatility.get(symbol, base_volatility)
            price_change = np.random.normal(0, volatility)
            new_price = data.price * (1 + price_change)

            # 更新数据
            data.high_24h = max(data.high_24h, new_price)
            data.low_24h = min(data.low_24h, new_price)
            data.change_24h += price_change
            data.volume_24h *= (1 + np.random.normal(0, 0.02))
            data.price = new_price
            data.timestamp = timestamp
            data.bid = new_price * (1 - np.random.uniform(0.0001, 0.0003))
            data.ask = new_price * (1 + np.random.uniform(0.0001, 0.0003))

            simulated_data[symbol] = data

        return simulated_data

    def _parse_binance_data(self, data: List) -> Dict:
        """
        解析Binance数据
        """
        parsed_data = {}
        
        for ticker in data:
            symbol = ticker.get('symbol')
            if symbol and symbol.endswith('USDT'):
                freqtrade_symbol = f"{symbol}"
                # Binance返回的是BTCUSDT格式，我们需要转换成BTC/USDT格式
                freqtrade_symbol = f"{symbol[:-4]}/{symbol[-4:]}"
                
                if freqtrade_symbol in self.symbol_mapping.values():
                    parsed_data[freqtrade_symbol] = {
                        'price': float(ticker.get('lastPrice', 0)),
                        'change_24h': float(ticker.get('priceChangePercent', 0)) / 100,
                        'volume_24h': float(ticker.get('volume', 0)),
                        'high_24h': float(ticker.get('highPrice', 0)),
                        'low_24h': float(ticker.get('lowPrice', 0)),
                        'open_24h': float(ticker.get('openPrice', 0)),
                        'market_cap': 0,  # Binance API不直接提供市值
                        'timestamp': time.time()
                    }
        
        return parsed_data
    
    def _parse_okx_data(self, data: Dict) -> Dict:
        parsed_data = {}
        try:
            items = data.get('data') or []
            for t in items:
                inst = t.get('instId')  # e.g., BTC-USDT
                if not inst or '-' not in inst:
                    continue
                base, quote = inst.split('-')
                symbol = f"{base}/{quote}"
                if symbol in self.symbol_mapping.values():
                    price = float(t.get('last') or 0.0)
                    high = float(t.get('high24h') or 0.0)
                    low = float(t.get('low24h') or 0.0)
                    openp = float(t.get('open24h') or 0.0)
                    change = (price / openp - 1.0) if openp > 0 else 0.0
                    vol = float(t.get('vol24h') or 0.0)
                    parsed_data[symbol] = {
                        'price': price,
                        'change_24h': change,
                        'volume_24h': vol,
                        'high_24h': high,
                        'low_24h': low,
                        'open_24h': openp,
                        'market_cap': 0.0,
                        'timestamp': time.time()
                    }
        except Exception:
            pass
        return parsed_data

    def _parse_huobi_data(self, data: Dict) -> Dict:
        parsed_data = {}
        try:
            items = data.get('data') or []
            for t in items:
                sym = t.get('symbol')  # e.g., btcusdt
                if not sym or not sym.endswith('usdt'):
                    continue
                base = sym[:-4].upper()
                symbol = f"{base}/USDT"
                if symbol in self.symbol_mapping.values():
                    price = float(t.get('close') or 0.0)
                    openp = float(t.get('open') or 0.0)
                    high = float(t.get('high') or 0.0)
                    low = float(t.get('low') or 0.0)
                    vol = float(t.get('amount') or 0.0)
                    change = (price / openp - 1.0) if openp > 0 else 0.0
                    parsed_data[symbol] = {
                        'price': price,
                        'change_24h': change,
                        'volume_24h': vol,
                        'high_24h': high,
                        'low_24h': low,
                        'open_24h': openp,
                        'market_cap': 0.0,
                        'timestamp': time.time()
                    }
        except Exception:
            pass
        return parsed_data
    
    def _parse_kraken_data(self, data: Dict) -> Dict:
        """
        解析Kraken数据
        """
        parsed_data = {}
        
        # Kraken的交易对映射
        kraken_symbol_mapping = {
            'XXBTZUSD': 'BTC/USDT',
            'XETHZUSD': 'ETH/USDT',
            'BNBUSDT': 'BNB/USDT',  # Kraken可能使用不同的符号
            'XXRPZUSD': 'XRP/USDT',
            'ADAUSD': 'ADA/USDT',
            'SOLUSD': 'SOL/USDT',
            'DOGEUSD': 'DOGE/USDT',
            'AVAXUSD': 'AVAX/USDT'
        }
        
        if 'result' in data:
            for pair, pair_data in data['result'].items():
                # 处理Kraken的特殊符号格式
                freqtrade_symbol = kraken_symbol_mapping.get(pair)
                if not freqtrade_symbol:
                    # 尝试直接映射（处理简单的符号）
                    base_currency = pair[:3] if pair.startswith('X') else pair[:-3]
                    quote_currency = pair[-3:] if pair.startswith('X') else pair[-3:]
                    if quote_currency == 'USD':
                        freqtrade_symbol = f"{base_currency}/USDT"  # 假设USDT价格与USD相近
                
                if freqtrade_symbol and freqtrade_symbol in self.symbol_mapping.values():
                    # Kraken数据格式: ['a': [ask], 'b': [bid], 'c': [last trade closed], 'v': [volume], 'p': [volume weighted average price], 't': [number of trades], 'l': [low], 'h': [high], 'o': [open]]
                    last_price = float(pair_data.get('c', [0])[0])
                    open_price = float(pair_data.get('o', [0])[0])
                    change_24h = (last_price / open_price - 1) if open_price > 0 else 0
                    
                    parsed_data[freqtrade_symbol] = {
                        'price': last_price,
                        'change_24h': change_24h,
                        'volume_24h': float(pair_data.get('v', [0])[1]),  # 24小时成交量
                        'high_24h': float(pair_data.get('h', [0])[1]),  # 24小时最高价
                        'low_24h': float(pair_data.get('l', [0])[1]),  # 24小时最低价
                        'open_24h': open_price,
                        'market_cap': 0,  # Kraken API不直接提供市值
                        'timestamp': time.time()
                    }
        
        return parsed_data
    
    def get_available_symbols(self) -> List[str]:
        """获取所有可用的交易对列表"""
        return list(self.symbol_mapping.values())

    def get_max_coin_list(self) -> List[str]:
        try:
            s = set()
            for v in self.symbol_mapping.values():
                s.add(v)
            for k in self.price_mapping.keys():
                s.add(f'{k}/USDT')
            return sorted(s)
        except Exception:
            return list(self.symbol_mapping.values())
