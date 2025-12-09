// 调试时间戳处理
fetch('/api/v1/trading/history?limit=3')
    .then(response => response.json())
    .then(data => {
        console.log('完整API响应:', data);

        if (data.success && data.data && data.data.history) {
            data.data.history.forEach((trade, index) => {
                console.log(`\n=== 交易 ${index + 1} ===`);
                console.log('完整对象:', trade);
                console.log('时间戳字段:', trade.timestamp);
                console.log('时间戳类型:', typeof trade.timestamp);

                // 测试时间转换
                if (trade.timestamp) {
                    const tradeDate = new Date(trade.timestamp * 1000);
                    const convertedTime = tradeDate.toLocaleString('zh-CN', {
                        year: 'numeric',
                        month: '2-digit',
                        day: '2-digit',
                        hour: '2-digit',
                        minute: '2-digit',
                        second: '2-digit',
                        hour12: false
                    });
                    console.log('转换结果:', convertedTime);
                    console.log('当前时间:', new Date().toLocaleString('zh-CN'));
                } else {
                    console.log('错误: 没有时间戳!');
                }
            });
        }
    })
    .catch(error => {
        console.error('API调用错误:', error);
    });