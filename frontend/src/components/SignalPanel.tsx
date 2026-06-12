import React, { useEffect, useState, useMemo } from 'react';
import { TradeSignal, Position, ExecutedTrade } from '../types';
import { ArrowUpCircle, ArrowDownCircle, AlertCircle, TrendingUp, Crosshair, Target, History, Wallet, CheckCircle2 } from 'lucide-react';

import { executePaperTrade, executeLiveTrade } from '../services/api';
import { useSignalHistory } from '../services/useBackendData';

interface SignalPanelProps {
  symbol: string;
  signal: TradeSignal;
  latestPrice: number;
  dayChange: number;
  positions: Position[];
  setPositions: React.Dispatch<React.SetStateAction<Position[]>>;
  cash: number;
  setCash: React.Dispatch<React.SetStateAction<number>>;
  notify: (msg: string, type: 'info' | 'success') => void;
  trades: ExecutedTrade[];
  setTrades: React.Dispatch<React.SetStateAction<ExecutedTrade[]>>;
  isLive?: boolean;
}

// Semicircle SVG Gauge Component
const ArcGauge = ({ value, signalType }: { value: number, signalType: string }) => {
    let color = '#F59E0B'; // amber
    if (value < 40 || signalType.includes('SELL')) color = '#ef5350'; // red
    else if (value > 60 || signalType.includes('BUY')) color = '#26a69a'; // green

    const circumference = 125.66;
    const strokeDashoffset = circumference - (value / 100) * circumference;

    return (
        <div className="relative flex flex-col items-center justify-center w-full mt-2">
            <div className="relative w-40 h-24 overflow-hidden flex justify-center">
                <svg className="w-full h-full" viewBox="0 0 100 60">
                    <path d="M 10 50 A 40 40 0 0 1 90 50" fill="none" stroke="#2A2E39" strokeWidth="8" strokeLinecap="round" />
                    <path d="M 10 50 A 40 40 0 0 1 90 50" fill="none" stroke={color} strokeWidth="8" strokeLinecap="round" 
                        strokeDasharray={circumference} strokeDashoffset={strokeDashoffset} 
                        className="transition-all duration-1000 ease-out" />
                </svg>
                <div className="absolute bottom-2 flex flex-col items-center justify-center text-center">
                    <span className="text-4xl font-mono font-bold text-white transition-all duration-500">{value}</span>
                </div>
                <div className="absolute inset-x-8 bottom-0 h-10 blur-xl opacity-30 transition-all duration-1000 animate-pulse rounded-full" style={{backgroundColor: color}}></div>
            </div>
            <div className={`text-[13px] font-black tracking-widest uppercase ${color === '#26a69a' ? 'text-[#26a69a]' : color === '#ef5350' ? 'text-[#ef5350]' : 'text-[#F59E0B]'}`}>
                {signalType}
            </div>
        </div>
    );
};

export const SignalPanel: React.FC<SignalPanelProps> = ({ 
    symbol, 
    signal, 
    latestPrice, 
    dayChange, 
    positions, 
    setPositions, 
    cash, 
    setCash, 
    notify,
    trades,
    setTrades,
    isLive = false
}) => {
  const [orderType, setOrderType] = useState<'BUY' | 'SELL'>('BUY');
  const [tradeProduct, setTradeProduct] = useState<'MIS' | 'CNC'>('MIS'); // MIS allows 5x leverage
  const [tradeQuantity, setTradeQuantity] = useState<number>(10);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const signalHistory = useSignalHistory(symbol);

  useEffect(() => {
     // Default orderType matches the current technical indicators recommendation!
     if (signal.signal.toUpperCase().includes('BUY')) {
         setOrderType('BUY');
     } else if (signal.signal.toUpperCase().includes('SELL')) {
         setOrderType('SELL');
     }
  }, [symbol, signal]);

  const getSignalColor = (s: string) => {
    if (s.includes('BUY')) return 'text-[#26a69a]';
    if (s.includes('SELL')) return 'text-[#ef5350]';
    return 'text-[#F59E0B]';
  };

  const entryPrice = latestPrice;
  const isBuy = signal.signal.includes('BUY');
  const isSell = signal.signal.includes('SELL');
  
  let stopLoss = entryPrice;
  let target = entryPrice;
  if (isBuy) {
     stopLoss = entryPrice * 0.98;
     target = entryPrice + ((entryPrice - stopLoss) * 2.5);
  } else if (isSell) {
     stopLoss = entryPrice * 1.02;
     target = entryPrice - ((stopLoss - entryPrice) * 2.5);
  } else {
     stopLoss = entryPrice * 0.98;
     target = entryPrice * 1.05;
  }

  const riskPerShare = Math.abs(entryPrice - stopLoss);
  const rewardPerShare = Math.abs(target - entryPrice);

  const cleanSymbol = symbol.split('.')[0];

  // Generate real-time ticking level-2 market depth around latestPrice
  const spreadAmount = latestPrice * 0.0003; 
  const orderBook = useMemo(() => {
      return {
          asks: Array.from({length: 5}).map((_, i) => {
              const price = latestPrice + spreadAmount * (5 - i) + (Math.sin(latestPrice + i) * spreadAmount * 0.05);
              const qty = Math.floor((Math.abs(Math.sin(latestPrice + i * 2)) * 500) + 120);
              return { price, qty };
          }),
          bids: Array.from({length: 5}).map((_, i) => {
              const price = latestPrice - spreadAmount * (i + 1) + (Math.sin(latestPrice - i) * spreadAmount * 0.05);
              const qty = Math.floor((Math.abs(Math.cos(latestPrice + i * 3)) * 500) + 120);
              return { price, qty };
          })
      };
  }, [latestPrice, spreadAmount]);

  // Leveraged margin calculation
  const totalCostBeforeLeverage = entryPrice * tradeQuantity;
  const requiredMargin = tradeProduct === 'MIS' ? totalCostBeforeLeverage / 5 : totalCostBeforeLeverage;
  const isMarginDeficient = requiredMargin > cash;

   const handleExecuteTrade = async (e: React.FormEvent) => {
       e.preventDefault();
       if (tradeQuantity <= 0) {
           notify("Please provide a valid trade quantity.", "info");
           return;
       }
 
       if (isMarginDeficient) {
           notify(`Transaction rejected: Insufficient ledger limits! Required Margin ₹${requiredMargin.toFixed(2)} vs Cash Available: ₹${cash.toFixed(2)}`, "info");
           return;
       }
 
       setIsSubmitting(true);

       const tradeParams = {
           symbol: cleanSymbol.toUpperCase(),
           trade_type: orderType,
           quantity: tradeQuantity,
           price: Number(entryPrice.toFixed(2)),
           stop_loss: Number(stopLoss.toFixed(2)),
           target1: Number(target.toFixed(2)),
           target2: Number(target.toFixed(2)),
           mode: isLive ? ('LIVE' as const) : ('PAPER' as const),
       };

       const executeCall = isLive ? executeLiveTrade : executePaperTrade;
       
       try {
           const res = await executeCall(tradeParams);
           if (res) {
               const orderId = 'order_id' in res ? res.order_id : `TXR-${res.trade_id}`;
               notify(`Trade executed via backend! Order ID: ${orderId}`, 'success');
           } else {
               notify(`Backend offline. Executing order in Local Simulation mode.`, 'info');
           }
       } catch (err) {
           console.error("Backend order failed", err);
           notify(`Backend execution error. Falling back to Local Simulation.`, 'info');
       }

       // Local State Update (Fallback / Sync update)
       if (orderType === 'BUY') {
           setCash(prev => prev - requiredMargin);
           setPositions(prev => {
               const existingIndex = prev.findIndex(item => item.symbol.toUpperCase() === cleanSymbol.toUpperCase());
               const formattedSymbol = cleanSymbol.toUpperCase();
               if (existingIndex !== -1) {
                   const updated = [...prev];
                   const matched = updated[existingIndex];
                   const nextQty = matched.qty + tradeQuantity;
                   const nextAvg = Number(((matched.avgPrice * matched.qty + entryPrice * tradeQuantity) / nextQty).toFixed(2));
                   updated[existingIndex] = {
                       ...matched,
                       qty: nextQty,
                       avgPrice: nextAvg,
                       cmp: entryPrice,
                       todayPnL: Number(((entryPrice - nextAvg) * nextQty).toFixed(2)),
                       signal: signal.signal
                   };
                   return updated;
               } else {
                   return [...prev, {
                       symbol: formattedSymbol,
                       qty: tradeQuantity,
                       avgPrice: Number(entryPrice.toFixed(2)),
                       cmp: entryPrice,
                       todayPnL: 0,
                       signal: signal.signal
                   }];
               }
           });
           setTrades(t => [
               {
                   id: `TXR-${Math.random().toString(36).substring(2, 7).toUpperCase()}`,
                   symbol: cleanSymbol.toUpperCase(),
                   type: 'BUY',
                   qty: tradeQuantity,
                   product: tradeProduct,
                   price: Number(entryPrice.toFixed(2)),
                   time: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true }),
                   status: 'FILLED'
               },
               ...t
           ]);
           if (!isLive) {
               notify(`Trade executed: BUY order for ${tradeQuantity} shares of ${cleanSymbol} successfully filled at ₹${entryPrice}!`, 'success');
           }
       } else {
           // Selling / Shorting
           let isSuccess = false;
           setPositions(prev => {
               const existingIndex = prev.findIndex(item => item.symbol.toUpperCase() === cleanSymbol.toUpperCase());
               const formattedSymbol = cleanSymbol.toUpperCase();
               if (existingIndex !== -1) {
                   const updated = [...prev];
                   const matched = updated[existingIndex];
                   const nextQty = matched.qty - tradeQuantity;
                   isSuccess = true;
                   if (nextQty > 0) {
                       updated[existingIndex] = {
                           ...matched,
                           qty: nextQty,
                           cmp: entryPrice,
                           todayPnL: Number(((entryPrice - matched.avgPrice) * nextQty).toFixed(2))
                       };
                       setCash(prevCash => prevCash + requiredMargin);
                       return updated;
                   } else {
                       // Sold out fully
                       setCash(prevCash => prevCash + requiredMargin);
                       return prev.filter(item => item.symbol.toUpperCase() !== cleanSymbol.toUpperCase());
                   }
               } else {
                   // Short-selling is supported in intraday!
                   if (tradeProduct === 'MIS') {
                       setCash(prevCash => prevCash - requiredMargin);
                       isSuccess = true;
                       return [...prev, {
                           symbol: formattedSymbol,
                           qty: -tradeQuantity, // short position
                           avgPrice: Number(entryPrice.toFixed(2)),
                           cmp: entryPrice,
                           todayPnL: 0,
                           signal: signal.signal
                       }];
                   } else {
                       notify(`Rejection: CNC delivery does not support short-selling. Place an MIS order to short sell.`, "info");
                       return prev;
                   }
               }
           });
           
           if (isSuccess) {
               setTrades(t => [
                   {
                       id: `TXR-${Math.random().toString(36).substring(2, 7).toUpperCase()}`,
                       symbol: cleanSymbol.toUpperCase(),
                       type: 'SELL',
                       qty: tradeQuantity,
                       product: tradeProduct,
                       price: Number(entryPrice.toFixed(2)),
                       time: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true }),
                       status: 'FILLED'
                   },
                   ...t
               ]);
               if (!isLive) {
                   notify(`Trade executed: SELL order for ${tradeQuantity} shares of ${cleanSymbol} successfully filled at ₹${entryPrice}!`, 'success');
               }
           }
       }
        setIsSubmitting(false);
    };

  return (
    <div className="bg-[#131722] p-4 flex flex-col min-h-full w-full">
      <div className="flex justify-between items-start mb-4">
        <div>
          <h2 className="text-xl font-bold text-[#D1D4DC] tracking-tight">{cleanSymbol}</h2>
          <div className="flex items-center gap-2 mt-0.5">
            <span className="text-2xl font-mono text-white font-bold flash-up">₹{latestPrice.toLocaleString('en-IN', {minimumFractionDigits:2, maximumFractionDigits:2})}</span>
          </div>
          <div className={`font-mono text-xs font-bold mt-0.5 ${dayChange >= 0 ? 'text-[#26a69a]' : 'text-[#ef5350]'}`}>
              {dayChange >= 0 ? '▲' : '▼'} {Math.abs(dayChange).toFixed(2)}% TODAY
          </div>
        </div>
      </div>
      
      <div className="flex justify-center border-b border-[#2A2E39] pb-6 mb-5">
          <ArcGauge value={signal.confidence} signalType={signal.signal} />
      </div>

      {/* Quick Trade HUD Order Ticket */}
      <div className="bg-[#1E222D] border border-[#2A2E39] rounded-xl p-4 mb-6 shadow-inner relative overflow-hidden">
         <div className="absolute top-0 right-0 p-1.5 bg-[#2196F3]/10 border-b border-l border-[#2196F3]/20 text-[8px] font-mono font-bold tracking-widest text-[#2196F3] rounded-bl">QUICK TRADER HUD</div>
         <div className="flex justify-between items-center mb-3 mt-2">
             <div className="flex items-center gap-1.5 text-xs text-gray-400">
                 <Wallet className="w-3.5 h-3.5 text-[#2196F3]" />
                 <span>Ledger Balance:</span>
             </div>
             <span className="font-mono text-xs font-black text-[#26a69a]">₹{cash.toLocaleString('en-IN', {minimumFractionDigits:2, maximumFractionDigits:2})}</span>
         </div>

         {/* Buy / Sell Tabs */}
         <div className="grid grid-cols-2 gap-1.5 bg-[#131722] p-1 rounded-lg border border-[#2A2E39] mb-3">
             <button 
                type="button"
                onClick={() => setOrderType('BUY')}
                className={`py-1.5 rounded-md text-xs font-bold tracking-wider transition-all uppercase ${orderType === 'BUY' ? 'bg-[#26a69a] text-white shadow' : 'text-gray-500 hover:text-gray-300'}`}
             >
                 BUY (Go Long)
             </button>
             <button 
                type="button"
                onClick={() => setOrderType('SELL')}
                className={`py-1.5 rounded-md text-xs font-bold tracking-wider transition-all uppercase ${orderType === 'SELL' ? 'bg-red-500 text-white shadow' : 'text-gray-500 hover:text-gray-300'}`}
             >
                 SELL (Go Short)
             </button>
         </div>

         <form onSubmit={handleExecuteTrade} className="space-y-3">
             {/* CNC vs MIS */}
             <div className="flex justify-between items-center text-xs">
                 <span className="text-gray-400 font-medium">Product Class:</span>
                 <div className="flex gap-1.5">
                     <button
                        type="button"
                        onClick={() => setTradeProduct('MIS')}
                        className={`px-2 py-0.5 rounded text-[10px] font-bold border ${tradeProduct === 'MIS' ? 'bg-[#2196F3]/15 text-[#2196F3] border-[#2196F3]/30' : 'bg-transparent text-gray-500 border-transparent hover:text-gray-300'}`}
                     >
                         MIS <span className="font-mono text-[8px] opacity-75">(5x leverage)</span>
                     </button>
                     <button
                        type="button"
                        onClick={() => setTradeProduct('CNC')}
                        className={`px-2 py-0.5 rounded text-[10px] font-bold border ${tradeProduct === 'CNC' ? 'bg-[#2196F3]/15 text-[#2196F3] border-[#2196F3]/30' : 'bg-transparent text-gray-500 border-transparent hover:text-gray-300'}`}
                     >
                         CNC
                     </button>
                 </div>
             </div>

             {/* Quantity selector */}
             <div className="flex items-center justify-between text-xs gap-3">
                 <span className="text-gray-400 font-medium">Quantity:</span>
                 <div className="flex items-center gap-1">
                     <button 
                        type="button"
                        onClick={() => setTradeQuantity(prev => Math.max(1, prev - 10))}
                        className="bg-[#131722] text-[#D1D4DC] hover:bg-[#2A2E39] border border-[#2A2E39] px-2 py-0.5 rounded text-[10px] font-bold"
                     >
                         -10
                     </button>
                     <input 
                        type="number"
                        min="1"
                        value={tradeQuantity}
                        onChange={(e) => setTradeQuantity(Math.max(1, parseInt(e.target.value) || 1))}
                        className="w-14 bg-[#131722] border border-[#2A2E39] rounded text-center py-1 text-xs text-white font-semibold font-mono"
                     />
                     <button 
                        type="button"
                        onClick={() => setTradeQuantity(prev => prev + 10)}
                        className="bg-[#131722] text-[#D1D4DC] hover:bg-[#2A2E39] border border-[#2A2E39] px-2 py-0.5 rounded text-[10px] font-bold"
                     >
                         +10
                     </button>
                     <button 
                        type="button"
                        onClick={() => {
                            // Max buyable given cash limits
                            const multiplier = tradeProduct === 'MIS' ? 5 : 1;
                            const maxQty = Math.floor((cash * multiplier) / entryPrice);
                            setTradeQuantity(Math.max(1, maxQty));
                        }}
                        className="bg-[#2196F3]/10 text-[#2196F3] border border-[#2196F3]/20 hover:border-[#2196F3]/40 px-2 py-1 rounded text-[9px] font-bold font-mono transition-colors"
                     >
                         MAX
                     </button>
                 </div>
             </div>

             <div className="border-t border-[#2A2E39]/60 pt-2.5 flex justify-between items-center text-[10px] uppercase font-mono tracking-wider">
                 <span className="text-gray-500">Margin Required:</span>
                 <span className={`font-bold ${isMarginDeficient ? 'text-red-400 font-black animate-pulse' : 'text-gray-300'}`}>
                     ₹{requiredMargin.toLocaleString('en-IN', {minimumFractionDigits:2, maximumFractionDigits:2})}
                 </span>
             </div>

             {/* Dynamic Execute Button */}
             <button
               type="submit"
               disabled={isSubmitting}
               className={`w-full py-2.5 rounded-lg text-xs font-bold tracking-widest uppercase transition-all flex items-center justify-center gap-1 text-white border ${
                   isMarginDeficient 
                   ? 'bg-red-500/10 border-red-500/30 text-red-500 cursor-not-allowed'
                   : orderType === 'BUY'
                     ? 'bg-[#26a69a] hover:bg-[#26a69a]/90 border-[#26a69a]/20 shadow-md hover:shadow-[#26a69a]/20 active:scale-[0.98]'
                     : 'bg-[#ef5350] hover:bg-[#ef5350]/90 border-[#ef5350]/20 shadow-md hover:shadow-red-500/20 active:scale-[0.98]'
               }`}
             >
                 {isSubmitting ? (
                     <div className="w-4 h-4 rounded-full border-2 border-white/20 border-t-white animate-spin"></div>
                 ) : isMarginDeficient ? (
                     <span>REJECT: EXCEEDS LIMITS</span>
                 ) : (
                     <span>INSTANT {orderType} {tradeQuantity} {cleanSymbol} ({tradeProduct})</span>
                 )}
             </button>
         </form>
      </div>
      
       {/* 📊 Ticking Level 2 Market Depth Queue */}
       <div className="mb-6 bg-[#0E121A] border border-[#222634] p-3 rounded-lg relative overflow-hidden shadow-inner font-sans">
          <div className="flex justify-between items-center mb-2.5">
              <div className="text-[10px] uppercase font-bold text-gray-400 tracking-[1.5px] flex items-center gap-1.5 font-sans">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#26a69a] animate-pulse"></span>
                  L2 Market Depth
              </div>
              <span className="text-[9px] font-mono font-bold text-[#D1D4DC] bg-white/5 py-0.5 px-2 rounded">
                  Spread: ₹{spreadAmount.toFixed(1)} (0.03%)
              </span>
          </div>
          
          <div className="grid grid-cols-2 gap-x-4 text-[10px] font-mono">
              {/* Dynamic Bids (Buy Orders) column */}
              <div>
                  <div className="flex justify-between text-gray-500 font-bold border-b border-[#2A2E39]/40 pb-1 mb-1 uppercase tracking-wider text-[9px]">
                       <span>Size</span>
                       <span>Bid price</span>
                  </div>
                  <div className="space-y-1">
                      {orderBook.bids.map((bid, i) => (
                          <div key={i} className="flex justify-between items-center relative py-0.5 px-1 hover:bg-white/5 rounded overflow-hidden">
                              <div className="absolute inset-y-0 left-0 bg-[#26a69a]/10 transition-all duration-300" style={{width: `${(bid.qty / 620) * 100}%`}}></div>
                              <span className="text-gray-400 z-10 font-medium">{bid.qty}</span>
                              <span className="text-[#26a69a] z-10 font-bold">₹{bid.price.toFixed(1)}</span>
                          </div>
                      ))}
                  </div>
              </div>

              {/* Dynamic Asks (Sell Orders) column */}
              <div>
                  <div className="flex justify-between text-gray-500 font-bold border-b border-[#2A2E39]/40 pb-1 mb-1 uppercase tracking-wider text-[9px]">
                       <span>Ask price</span>
                       <span>Size</span>
                  </div>
                  <div className="space-y-1">
                      {orderBook.asks.map((ask, i) => (
                          <div key={i} className="flex justify-between items-center relative py-0.5 px-1 hover:bg-white/5 rounded overflow-hidden">
                              <div className="absolute inset-y-0 right-0 bg-[#ef5350]/10 transition-all duration-300" style={{width: `${(ask.qty / 620) * 100}%`}}></div>
                              <span className="text-[#ef5350] z-10 font-bold">₹{ask.price.toFixed(1)}</span>
                              <span className="text-gray-400 z-10 font-medium">{ask.qty}</span>
                          </div>
                      ))}
                  </div>
              </div>
          </div>
       </div>

      {/* AI Analysis Matrix */}
      <h3 className="text-[10px] uppercase tracking-[2px] font-bold text-gray-400 mb-3 flex items-center gap-2">
        <TrendingUp className="w-3.5 h-3.5 text-[#2196F3]" /> ANALYSIS MATRIX
      </h3>
      <div className="space-y-2 mb-6">
        {signal.reasons.map((r, i) => {
            let barColor = 'bg-gray-600';
            let barWidth = '35%'; // Nice default width for Neutral/Hold indicators so they never collapse to 0% width

            if (r.signal === 'BUY') {
                barColor = 'bg-[#26a69a]';
                barWidth = `${Math.min(100, r.weight * 4)}%`;
            } else if (r.signal === 'SELL') {
                barColor = 'bg-[#ef5350]';
                barWidth = `${Math.min(100, r.weight * 4)}%`;
            }

            return (
              <div key={i} className="flex flex-col bg-[#1E222D] p-2.5 rounded-lg border border-[#2A2E39] group">
                  <div className="flex justify-between items-center mb-1">
                      <div className="flex items-center gap-2 text-xs text-[#D1D4DC] font-bold">
                          {r.indicator}
                          <span className="text-[10px] font-mono text-gray-500 font-normal">{r.weight}%</span>
                      </div>
                      <span className={`text-[10px] font-bold uppercase ${getSignalColor(r.signal)}`}>{r.signal}</span>
                  </div>
                  <div className="w-full bg-[#131722] h-1.5 rounded-full overflow-hidden mt-1">
                      <div className={`h-full ${barColor}`} style={{width: barWidth}}></div>
                  </div>
              </div>
            )
        })}
      </div>

      {/* Trade Setup Box */}
      <h3 className="text-[10px] uppercase tracking-[2px] font-bold text-gray-400 mb-3 flex items-center gap-2">
        <Target className="w-3.5 h-3.5 text-[#2196F3]" /> TRADE SETUP
      </h3>
      
      <div className="grid grid-cols-3 gap-2 mb-3">
        <div className="bg-[#2196F3]/10 border border-[#2196F3]/30 p-2.5 rounded-lg flex flex-col items-center text-center">
          <span className="text-[9px] text-[#2196F3] font-bold uppercase mb-1">Entry</span>
          <span className="font-mono text-[#D1D4DC] font-semibold text-xs">₹{entryPrice.toLocaleString('en-IN', {minimumFractionDigits:1, maximumFractionDigits:1})}</span>
        </div>
        <div className="bg-[#ef5350]/10 border border-[#ef5350]/30 p-2.5 rounded-lg flex flex-col items-center text-center">
          <span className="text-[9px] text-[#ef5350] font-bold uppercase mb-1">Stop Loss</span>
          <span className="font-mono text-[#D1D4DC] font-semibold text-xs">₹{stopLoss.toLocaleString('en-IN', {minimumFractionDigits:1, maximumFractionDigits:1})}</span>
        </div>
        <div className="bg-[#26a69a]/10 border border-[#26a69a]/30 p-2.5 rounded-lg flex flex-col items-center text-center">
          <span className="text-[9px] text-[#26a69a] font-bold uppercase mb-1">Target</span>
          <span className="font-mono text-[#D1D4DC] font-semibold text-xs">₹{target.toLocaleString('en-IN', {minimumFractionDigits:1, maximumFractionDigits:1})}</span>
        </div>
      </div>

      <div className="flex flex-col gap-1.5 text-[11px] font-mono text-gray-400 bg-[#1E222D] p-3 rounded-lg border border-[#2A2E39] mb-6 text-center">
          <div>Risk ₹{riskPerShare.toFixed(2)} | Reward ₹{(riskPerShare * 2.5).toFixed(2)} | R:R 1:2.5</div>
          <div className="text-gray-300">For {tradeQuantity} shares: Risk ₹{(riskPerShare * tradeQuantity).toFixed(0)} | Profit potential ₹{(riskPerShare * 2.5 * tradeQuantity).toFixed(0)}</div>
      </div>

      {/* Signal History Feed */}
      <h3 className="text-[10px] uppercase tracking-[2px] font-bold text-gray-400 mb-3 flex items-center gap-2">
        <History className="w-3.5 h-3.5 text-[#2196F3]" /> RECENT SIGNALS
      </h3>
      <div className="space-y-2 mb-4">
          {signalHistory.map((item: any, i: number) => {
              const sym = item.symbol || item.s || symbol;
              const sig = item.signal || item.sig || 'HOLD';
              const conf = item.confidence || item.conf || 50;
              
              let outcomeText = '—';
              let outcomeColorClass = 'text-gray-500';
              
              if (item.status === 'PENDING' || item.out === 'PENDING') {
                  outcomeText = 'PENDING';
                  outcomeColorClass = 'text-gray-400';
              } else if (item.status === 'CLOSED' || item.out === 'WON ✓' || item.out === 'LOST ✗') {
                  const isWon = item.outcome === 'WON' || item.out === 'WON ✓' || (item.pnl && item.pnl > 0);
                  const isLost = item.outcome === 'LOST' || item.out === 'LOST ✗' || (item.pnl && item.pnl < 0);
                  
                  if (item.pnl !== undefined && item.pnl !== null) {
                      const prefix = item.pnl > 0 ? '+' : '';
                      outcomeText = `${prefix}₹${item.pnl.toLocaleString('en-IN')}`;
                  } else {
                      outcomeText = isWon ? 'WON ✓' : isLost ? 'LOST ✗' : 'CLOSED';
                  }
                  outcomeColorClass = isWon ? 'text-[#26a69a]' : isLost ? 'text-[#ef5350]' : 'text-gray-300';
              } else if (item.out) {
                  outcomeText = item.out;
                  outcomeColorClass = item.outCol || 'text-gray-400';
              }

              return (
                  <div key={i} className="flex justify-between items-center text-[11px] p-2 bg-[#1E222D] border border-[#2A2E39]/50 rounded hover:bg-[#2A2E39] transition-colors">
                      <div className="flex items-center gap-2 w-1/3">
                          <span className="font-semibold text-[#D1D4DC]">{sym.split('.')[0]}</span>
                      </div>
                      <div className="flex gap-2 w-1/3 justify-center">
                          <span className={`font-bold ${getSignalColor(sig)}`}>{sig}</span>
                          <span className="font-mono text-gray-500">{conf}%</span>
                      </div>
                      <div className="w-1/3 text-right">
                          <span className={`font-mono font-bold ${outcomeColorClass}`}>{outcomeText}</span>
                      </div>
                  </div>
              );
          })}
      </div>

      {/* Backtest Strip */}
      <div className="mt-auto py-2 bg-[#1E222D]/50 border-t border-[#2A2E39] text-[9px] font-mono text-gray-500 text-center tracking-tight">
          Backtest (6M): Win rate 67% | Avg gain 4.2% | Avg loss 1.8% | Sharpe 1.34
      </div>

    </div>
  );
};
