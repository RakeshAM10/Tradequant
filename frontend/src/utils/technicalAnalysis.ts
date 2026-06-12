import { Candle, SignalReason, TradeSignal, TechnicalIndicators, SignalType } from '../types';

export function calculateSMA(data: number[], period: number): (number | null)[] {
  const result: (number | null)[] = [];
  for (let i = 0; i < data.length; i++) {
    if (i < period - 1) {
      result.push(null);
    } else {
      let sum = 0;
      for (let j = 0; j < period; j++) {
        sum += data[i - j];
      }
      result.push(sum / period);
    }
  }
  return result;
}

export function calculateEMA(data: number[], period: number): (number | null)[] {
  const result: (number | null)[] = [];
  const k = 2 / (period + 1);
  let ema: number | null = null;

  for (let i = 0; i < data.length; i++) {
    if (i < period - 1) {
      result.push(null);
      if (i === period - 2) {
        // Calculate initial SMA for the first EMA point
        let sum = 0;
        for (let j = 0; j < period - 1; j++) sum += data[j];
        ema = (sum + data[i]) / period;
      }
    } else if (i === period - 1) {
      result.push(ema);
    } else {
      ema = data[i] * k + ema! * (1 - k);
      result.push(ema);
    }
  }
  return result;
}

export function calculateRSI(closes: number[], period: number = 14): (number | null)[] {
  const result: (number | null)[] = [];
  if (closes.length < period) return closes.map(() => null);

  let gains = 0;
  let losses = 0;

  for (let i = 1; i <= period; i++) {
    const diff = closes[i] - closes[i - 1];
    if (diff > 0) gains += diff;
    else losses -= diff;
  }

  let avgGain = gains / period;
  let avgLoss = losses / period;

  for (let i = 0; i < closes.length; i++) {
    if (i <= period) {
      result.push(i === period ? 100 - 100 / (1 + avgGain / (avgLoss === 0 ? 0.001 : avgLoss)) : null);
      continue;
    }

    const diff = closes[i] - closes[i - 1];
    const currentGain = diff > 0 ? diff : 0;
    const currentLoss = diff < 0 ? -diff : 0;

    avgGain = (avgGain * (period - 1) + currentGain) / period;
    avgLoss = (avgLoss * (period - 1) + currentLoss) / period;

    const rs = avgGain / (avgLoss === 0 ? 0.001 : avgLoss);
    result.push(100 - 100 / (1 + rs));
  }
  return result;
}

export function calculateMACD(closes: number[], fast = 12, slow = 26, signal = 9) {
  const emaFast = calculateEMA(closes, fast);
  const emaSlow = calculateEMA(closes, slow);
  
  const macdLine: (number | null)[] = [];
  const validMacdValues: number[] = [];

  for (let i = 0; i < closes.length; i++) {
    if (emaFast[i] !== null && emaSlow[i] !== null) {
      const val = emaFast[i]! - emaSlow[i]!;
      macdLine.push(val);
      validMacdValues.push(val);
    } else {
      macdLine.push(null);
    }
  }

  const signalLineValid = calculateEMA(validMacdValues, signal);
  const signalLine: (number | null)[] = [];
  const histogram: (number | null)[] = [];

  let signalIdx = 0;
  for (let i = 0; i < closes.length; i++) {
    if (macdLine[i] !== null) {
      const sigVal = signalLineValid[signalIdx];
      signalLine.push(sigVal);
      histogram.push(sigVal !== null ? macdLine[i]! - sigVal : null);
      signalIdx++;
    } else {
      signalLine.push(null);
      histogram.push(null);
    }
  }

  return { macdLine, signalLine, histogram };
}

export function calculateBollingerBands(closes: number[], period: number = 20, multiplier: number = 2) {
  const upper: (number | null)[] = [];
  const middle = calculateSMA(closes, period);
  const lower: (number | null)[] = [];

  for (let i = 0; i < closes.length; i++) {
    if (i < period - 1) {
      upper.push(null);
      lower.push(null);
    } else {
      const slice = closes.slice(i - period + 1, i + 1);
      const mean = middle[i]!;
      const squaredDiffs = slice.map(val => Math.pow(val - mean, 2));
      const variance = squaredDiffs.reduce((a, b) => a + b, 0) / period;
      const stdDev = Math.sqrt(variance);
      
      upper.push(mean + multiplier * stdDev);
      lower.push(mean - multiplier * stdDev);
    }
  }

  return { upper, middle, lower };
}

export function computeIndicators(candles: Candle[]): TechnicalIndicators {
  const closes = candles.map(c => c.close);
  return {
    ma20: calculateSMA(closes, 20),
    ma50: calculateSMA(closes, 50),
    ma200: calculateSMA(closes, 200),
    rsi: calculateRSI(closes, 14),
    macd: calculateMACD(closes, 12, 26, 9),
    bollinger: calculateBollingerBands(closes, 20, 2)
  };
}

export function generateSignal(candles: Candle[], indicators: TechnicalIndicators): TradeSignal {
  const lastIdx = candles.length - 1;
  const prevIdx = candles.length - 2;
  
  if (lastIdx < 50) return { signal: 'HOLD', confidence: 50, reasons: [], entry: 0, stopLoss: 0, target: 0, riskReward: 0 };

  const currentPrice = candles[lastIdx].close;
  
  const currentRSI = indicators.rsi[lastIdx];
  const currentMA20 = indicators.ma20[lastIdx];
  const currentMA50 = indicators.ma50[lastIdx];
  const prevMA20 = indicators.ma20[prevIdx];
  const prevMA50 = indicators.ma50[prevIdx];
  const currentMACD = indicators.macd.macdLine[lastIdx];
  const currentSignal = indicators.macd.signalLine[lastIdx];
  const prevMACD = indicators.macd.macdLine[prevIdx];
  const prevSignal = indicators.macd.signalLine[prevIdx];
  const currentBB_upper = indicators.bollinger.upper[lastIdx];
  const currentBB_lower = indicators.bollinger.lower[lastIdx];
  const currentVolume = candles[lastIdx].volume;
  const avgVolume = candles.slice(lastIdx-10, lastIdx).reduce((sum, c) => sum + c.volume, 0) / 10;

  const reasons: SignalReason[] = [];
  let score = 0; // -100 to 100

  // 1. MA Crossover (Weight: 25)
  if (prevMA20 !== null && prevMA50 !== null && currentMA20 !== null && currentMA50 !== null) {
    if (prevMA20 <= prevMA50 && currentMA20 > currentMA50) {
      reasons.push({ indicator: 'Moving Average', condition: 'MA20 crossed above MA50', signal: 'BUY', weight: 25 });
      score += 25;
    } else if (prevMA20 >= prevMA50 && currentMA20 < currentMA50) {
      reasons.push({ indicator: 'Moving Average', condition: 'MA20 crossed below MA50', signal: 'SELL', weight: 25 });
      score -= 25;
    } else if (currentMA20 > currentMA50) {
       reasons.push({ indicator: 'Moving Average', condition: 'Uptrend: MA20 > MA50', signal: 'BUY', weight: 25 });
       score += 25;
    } else {
       reasons.push({ indicator: 'Moving Average', condition: 'Downtrend: MA20 < MA50', signal: 'SELL', weight: 25 });
       score -= 25;
    }
  }

  // 2. RSI (Weight: 20)
  if (currentRSI !== null) {
    if (currentRSI < 30) {
      reasons.push({ indicator: 'RSI', condition: `RSI at ${currentRSI.toFixed(1)} - Oversold`, signal: 'BUY', weight: 20 });
      score += 20;
    } else if (currentRSI > 70) {
      reasons.push({ indicator: 'RSI', condition: `RSI at ${currentRSI.toFixed(1)} - Overbought`, signal: 'SELL', weight: 20 });
      score -= 20;
    } else {
      reasons.push({ indicator: 'RSI', condition: `RSI at ${currentRSI.toFixed(1)} - Neutral`, signal: 'NEUTRAL', weight: 0 });
    }
  }

  // 3. MACD (Weight: 20)
  if (currentMACD !== null && currentSignal !== null && prevMACD !== null && prevSignal !== null) {
    if (prevMACD <= prevSignal && currentMACD > currentSignal) {
       reasons.push({ indicator: 'MACD', condition: 'MACD crossed above Signal line', signal: 'BUY', weight: 20 });
       score += 20;
    } else if (prevMACD >= prevSignal && currentMACD < currentSignal) {
       reasons.push({ indicator: 'MACD', condition: 'MACD crossed below Signal line', signal: 'SELL', weight: 20 });
       score -= 20;
    } else if (currentMACD > currentSignal) {
       reasons.push({ indicator: 'MACD', condition: 'MACD is Bullish', signal: 'BUY', weight: 20 });
       score += 20;
    } else {
       reasons.push({ indicator: 'MACD', condition: 'MACD is Bearish', signal: 'SELL', weight: 20 });
       score -= 20;
    }
  }

  // 4. Bollinger Bands (Weight: 15)
  if (currentBB_upper !== null && currentBB_lower !== null) {
    if (currentPrice < currentBB_lower * 1.01) {
       reasons.push({ indicator: 'Bollinger Bands', condition: 'Price near lower band - Reversal expected', signal: 'BUY', weight: 15 });
       score += 15;
    } else if (currentPrice > currentBB_upper * 0.99) {
       reasons.push({ indicator: 'Bollinger Bands', condition: 'Price near upper band - Reversal expected', signal: 'SELL', weight: 15 });
       score -= 15;
    } else {
       reasons.push({ indicator: 'Bollinger Bands', condition: 'Price within normal range', signal: 'NEUTRAL', weight: 0 });
    }
  }

  // 5. Volume Confirmation (Weight: 10)
  if (currentVolume > avgVolume * 1.5) {
     if (candles[lastIdx].close > candles[lastIdx].open) {
        reasons.push({ indicator: 'Volume', condition: 'High volume on bullish candle', signal: 'BUY', weight: 10 });
        score += 10;
     } else {
        reasons.push({ indicator: 'Volume', condition: 'High volume on bearish candle', signal: 'SELL', weight: 10 });
        score -= 10;
     }
  } else {
     reasons.push({ indicator: 'Volume', condition: 'Average volume', signal: 'NEUTRAL', weight: 0 });
  }

  // 6. Support/Resistance proxy (Weight: 10)
  // Find local min/max over last 20 periods
  let min20 = Infinity;
  let max20 = -Infinity;
  for(let i=Math.max(0, lastIdx-20); i<=lastIdx; i++) {
     if(candles[i].low < min20) min20 = candles[i].low;
     if(candles[i].high > max20) max20 = candles[i].high;
  }
  
  if (currentPrice < min20 * 1.02) {
     reasons.push({ indicator: 'Support/Resistance', condition: 'Trading near local support', signal: 'BUY', weight: 10 });
     score += 10;
  } else if (currentPrice > max20 * 0.98) {
     reasons.push({ indicator: 'Support/Resistance', condition: 'Trading near local resistance', signal: 'SELL', weight: 10 });
     score -= 10;
  } else {
     reasons.push({ indicator: 'Support/Resistance', condition: 'Middle of trading range', signal: 'NEUTRAL', weight: 0 });
  }

  let finalSignal: SignalType = 'HOLD';
  if (score > 60) finalSignal = 'STRONG BUY';
  else if (score > 20) finalSignal = 'BUY';
  else if (score < -60) finalSignal = 'STRONG SELL';
  else if (score < -20) finalSignal = 'SELL';

  const confidence = Math.min(100, Math.floor(Math.abs(score) / 100 * 50 + 50)); // 50-100 scale based on how strong score is
  
  // Calculate Target and Stop Loss
  const atr = (max20 - min20) / 20; // Rough proxy for ATR
  let target = 0;
  let stopLoss = 0;
  
  if (score > 0) {
      stopLoss = currentPrice - (atr * 2);
      target = currentPrice + (atr * 4);
  } else if (score < 0) {
      stopLoss = currentPrice + (atr * 2);
      target = currentPrice - (atr * 4);
  } else {
      stopLoss = currentPrice * 0.95;
      target = currentPrice * 1.05;
  }

  const risk = Math.abs(currentPrice - stopLoss);
  const reward = Math.abs(target - currentPrice);
  const riskReward = risk > 0 ? reward / risk : 0;

  return {
    signal: finalSignal,
    confidence,
    reasons,
    entry: currentPrice,
    stopLoss: Number(stopLoss.toFixed(2)),
    target: Number(target.toFixed(2)),
    riskReward: Number(riskReward.toFixed(2))
  };
}
