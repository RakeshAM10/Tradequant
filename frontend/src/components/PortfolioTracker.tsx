import React, { useMemo } from 'react';
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';
import { Position, ExecutedTrade } from '../types';

interface PortfolioTrackerProps {
  positions: Position[];
  setPositions: React.Dispatch<React.SetStateAction<Position[]>>;
  cash: number;
  setCash: React.Dispatch<React.SetStateAction<number>>;
  notify: (msg: string, type: 'info' | 'success') => void;
  trades?: ExecutedTrade[];
  setTrades?: React.Dispatch<React.SetStateAction<ExecutedTrade[]>>;
}

// Custom SVG Donut Chart
const SVGDonut = ({ data, colors }: { data: { value: number, label: string }[], colors: string[] }) => {
    const total = data.reduce((acc, d) => acc + d.value, 0);
    const radius = 80;
    const circumference = 2 * Math.PI * radius;
    let currentOffset = 0;

    if (total === 0) {
        return (
            <svg viewBox="0 0 200 200" className="w-full h-full">
                <circle cx="100" cy="100" r={radius} fill="transparent" stroke="#2A2E39" strokeWidth="30" />
            </svg>
        );
    }

    return (
        <svg viewBox="0 0 200 200" className="w-full h-full transform -rotate-90">
            {data.map((d, i) => {
                const fraction = d.value / total;
                const dasharray = fraction * circumference;
                const dashoffset = -currentOffset;
                currentOffset += dasharray;
                
                const strokeDasharray = data.length > 1 && fraction < 1
                    ? `${Math.max(0, dasharray - 2)} ${circumference}`
                    : `${dasharray} ${circumference}`;

                return (
                    <circle
                        key={i}
                        cx="100"
                        cy="100"
                        r={radius}
                        fill="transparent"
                        stroke={colors[i % colors.length]}
                        strokeWidth="30"
                        strokeDasharray={strokeDasharray}
                        strokeDashoffset={dashoffset}
                        className="transition-all duration-1000 ease-in-out cursor-pointer hover:opacity-80"
                    />
                );
            })}
        </svg>
    );
};

export const PortfolioTracker: React.FC<PortfolioTrackerProps> = ({ 
    positions, 
    setPositions, 
    cash, 
    setCash, 
    notify,
    trades,
    setTrades
}) => {
    const totalInvested = useMemo(() => positions.reduce((acc, p) => acc + (Math.abs(p.qty) * p.avgPrice), 0), [positions]);
    const totalValue = useMemo(() => positions.reduce((acc, p) => acc + (Math.abs(p.qty) * p.cmp), 0), [positions]);
    const totalPnl = totalValue - totalInvested;
    const totalPnlPercent = totalInvested > 0 ? (totalPnl / totalInvested) * 100 : 0;
    
    const todayTotalPnl = useMemo(() => positions.reduce((acc, p) => acc + p.todayPnL, 0), [positions]);
    const todayPnlPercent = totalValue > 0 ? (todayTotalPnl / totalValue) * 100 : 0;


    // Dynamic Sector Allocation based on existing positions
    const sectors = useMemo(() => {
        if (positions.length === 0) {
            return [
                { label: 'Unallocated Cash', value: 100 }
            ];
        }
        const mapping: Record<string, string> = {
            RELIANCE: 'Energy',
            TCS: 'IT',
            INFY: 'IT',
            HDFCBANK: 'Finance',
            ITC: 'FMCG',
            WIPRO: 'IT'
        };
        const sectorValueMap: Record<string, number> = {};
        positions.forEach(p => {
            const sec = mapping[p.symbol.toUpperCase()] || 'Other';
            const value = Math.abs(p.qty) * p.cmp;
            sectorValueMap[sec] = (sectorValueMap[sec] || 0) + value;
        });

        const sum = Object.values(sectorValueMap).reduce((a, b) => a + b, 0);
        return Object.keys(sectorValueMap).map(sec => ({
            label: sec,
            value: Number(((sectorValueMap[sec] / sum) * 100).toFixed(0))
        }));
    }, [positions]);

    const COLORS = ['#2196F3', '#9c27b0', '#F59E0B', '#26a69a', '#ef5350'];

    const getSignalStyle = (sig: string) => {
        if (sig.includes('BUY')) return 'text-[#26a69a] bg-[#26a69a]/10 border-[#26a69a]/30';
        if (sig.includes('SELL')) return 'text-[#ef5350] bg-[#ef5350]/10 border-[#ef5350]/30';
        return 'text-[#F59E0B] bg-[#F59E0B]/10 border-[#F59E0B]/30';
    };

    const handleBuyMore = (symbol: string, currentPrice: number) => {
        const qtyToBuy = 10;
        const totalCostBeforeLeverage = currentPrice * qtyToBuy;
        const requiredMargin = totalCostBeforeLeverage / 5; // MIS 5x leverage default
        if (cash < requiredMargin) {
            notify(`Order rejected: Insufficient cash limit! Required margin for 10 shares of ${symbol}: ₹${requiredMargin.toFixed(1)} vs available cash ₹${cash.toFixed(1)}`, 'info');
            return;
        }

        setCash(prev => prev - requiredMargin);
        setPositions(prev => prev.map(pos => {
            if (pos.symbol.toUpperCase() === symbol.toUpperCase()) {
                const nextQty = pos.qty + qtyToBuy;
                const nextAvg = Number(((pos.avgPrice * pos.qty + currentPrice * qtyToBuy) / nextQty).toFixed(2));
                return {
                    ...pos,
                    qty: nextQty,
                    avgPrice: nextAvg,
                    todayPnL: Number(((currentPrice - nextAvg) * nextQty).toFixed(2))
                };
            }
            return pos;
        }));

        if (setTrades) {
            setTrades(t => [
                {
                    id: `TXR-${Math.random().toString(36).substring(2, 7).toUpperCase()}`,
                    symbol: symbol.toUpperCase(),
                    type: 'BUY',
                    qty: qtyToBuy,
                    product: 'MIS',
                    price: Number(currentPrice.toFixed(2)),
                    time: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true }),
                    status: 'FILLED'
                },
                ...t
            ]);
        }
        notify(`Filled: BUY 10 more shares of ${symbol} successfully filled at ₹${currentPrice}!`, 'success');
    };

    const handleSellOne = (symbol: string, currentPrice: number) => {
        const qtyToSell = 10;
        setPositions(prev => {
            const matched = prev.find(pos => pos.symbol.toUpperCase() === symbol.toUpperCase());
            if (!matched) return prev;

            const nextQty = matched.qty - qtyToSell;
            const refundValue = (currentPrice * qtyToSell) / 5; // MIS leverage adjustment
            setCash(prevCash => prevCash + refundValue);

            if (nextQty > 0) {
                const updated = prev.map(pos => pos.symbol.toUpperCase() === symbol.toUpperCase() ? {
                    ...pos,
                    qty: nextQty,
                    todayPnL: Number(((currentPrice - pos.avgPrice) * nextQty).toFixed(2))
                } : pos);
                
                if (setTrades) {
                    setTrades(t => [
                        {
                            id: `TXR-${Math.random().toString(36).substring(2, 7).toUpperCase()}`,
                            symbol: symbol.toUpperCase(),
                            type: 'SELL',
                            qty: qtyToSell,
                            product: 'MIS',
                            price: Number(currentPrice.toFixed(2)),
                            time: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true }),
                            status: 'FILLED'
                        },
                        ...t
                    ]);
                }
                return updated;
            } else {
                // Fully closed
                if (setTrades) {
                    setTrades(t => [
                        {
                            id: `TXR-${Math.random().toString(36).substring(2, 7).toUpperCase()}`,
                            symbol: symbol.toUpperCase(),
                            type: 'SELL',
                            qty: qtyToSell,
                            product: 'MIS',
                            price: Number(currentPrice.toFixed(2)),
                            time: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true }),
                            status: 'FILLED'
                        },
                        ...t
                    ]);
                }
                return prev.filter(pos => pos.symbol.toUpperCase() !== symbol.toUpperCase());
            }
        });
        notify(`Filled: SELL 10 shares of ${symbol} successfully filled at ₹${currentPrice}!`, 'success');
    };

    return (
        <div className="flex flex-col gap-4 min-h-full animate-in fade-in duration-300">
             <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div className="bg-[#131722] border border-[#2A2E39] p-5 rounded-lg flex flex-col justify-between">
                    <h3 className="text-[10px] uppercase tracking-[2px] font-bold text-gray-400 mb-1">Total Invested</h3>
                    <div className="text-xl font-bold text-[#D1D4DC] font-mono">₹{totalInvested.toLocaleString('en-IN', {minimumFractionDigits: 0, maximumFractionDigits:0})}</div>
                </div>
                <div className="bg-[#131722] border border-[#2A2E39] p-5 rounded-lg flex flex-col justify-between">
                    <h3 className="text-[10px] uppercase tracking-[2px] font-bold text-gray-400 mb-1">Current Value</h3>
                    <div className="text-xl font-bold text-[#D1D4DC] font-mono">₹{totalValue.toLocaleString('en-IN', {minimumFractionDigits: 0, maximumFractionDigits: 0})}</div>
                </div>
                <div className="bg-[#131722] border border-[#2A2E39] p-5 rounded-lg flex flex-col justify-between">
                    <h3 className="text-[10px] uppercase tracking-[2px] font-bold text-gray-400 mb-1">Total Net P&L</h3>
                    <div className={`text-xl font-bold font-mono flex items-baseline gap-2 ${totalPnl >= 0 ? 'text-[#26a69a]' : 'text-[#ef5350]'}`}>
                        {totalPnl >= 0 ? '+' : ''}₹{totalPnl.toLocaleString('en-IN', {minimumFractionDigits: 0, maximumFractionDigits: 0})}
                        <span className="text-sm font-medium">({totalPnlPercent >= 0 ? '+' : ''}{totalPnlPercent.toFixed(2)}%)</span>
                    </div>
                </div>
                <div className="bg-[#131722] border border-[#2A2E39] p-5 rounded-lg flex flex-col justify-between">
                    <h3 className="text-[10px] uppercase tracking-[2px] font-bold text-gray-400 mb-1">Today's Live P&L</h3>
                    <div className={`text-xl font-bold font-mono flex items-baseline gap-2 ${todayTotalPnl >= 0 ? 'text-[#26a69a]' : 'text-[#ef5350]'}`}>
                        {todayTotalPnl >= 0 ? '+' : ''}₹{todayTotalPnl.toLocaleString('en-IN', {minimumFractionDigits: 0, maximumFractionDigits: 0})}
                        <span className="text-sm font-medium">({todayPnlPercent >= 0 ? '+' : ''}{todayPnlPercent.toFixed(2)}%)</span>
                    </div>
                </div>
            </div>

            <div className="bg-[#131722] border border-[#2A2E39] rounded-lg p-5">
                <div className="flex justify-between items-center mb-4">
                    <h3 className="text-[10px] uppercase tracking-[2px] font-bold text-gray-400">HOLDINGS LEDGER</h3>
                    <span className="text-[10px] bg-[#1E222D] border border-[#2A2E39] text-[#2196F3] font-bold font-mono px-2 py-1 rounded">
                         AVAILABLE LIQUID MARGIN CASH: ₹{cash.toLocaleString('en-IN', {minimumFractionDigits:2})}
                    </span>
                </div>
                {positions.length === 0 ? (
                    <div className="p-8 text-center text-gray-400 text-sm border border-dashed border-[#2A2E39] rounded-lg">
                        <p className="font-semibold text-[#D1D4DC]">No active trade holdings book found.</p>
                        <p className="text-xs text-gray-500 mt-1">Visit the AI Dashboard, inspect technical analysis confirmations, and execute instant positions inside the Trading HUD!</p>
                    </div>
                ) : (
                    <div className="overflow-x-auto custom-scrollbar">
                        <table className="w-full text-left text-sm text-[#D1D4DC] border-separate border-spacing-0">
                            <thead className="text-[10px] uppercase bg-[#1E222D] text-gray-400 tracking-wider">
                                <tr>
                                    <th className="px-4 py-3 rounded-tl border-t border-l border-b border-[#2A2E39]">Stock</th>
                                    <th className="px-4 py-3 text-right border-t border-b border-[#2A2E39]">Qty</th>
                                    <th className="px-4 py-3 text-right border-t border-b border-[#2A2E39]">Avg. Price</th>
                                    <th className="px-4 py-3 text-right border-t border-b border-[#2A2E39]">CMP</th>
                                    <th className="px-4 py-3 text-right border-t border-b border-[#2A2E39]">P&L (₹)</th>
                                    <th className="px-4 py-3 text-right border-t border-b border-[#2A2E39]">P&L (%)</th>
                                    <th className="px-4 py-3 text-center border-t border-b border-[#2A2E39]">AI Signal</th>
                                    <th className="px-4 py-3 rounded-tr text-center border-t border-r border-b border-[#2A2E39]">Action</th>
                                </tr>
                            </thead>
                            <tbody>
                                {positions.map((p, i) => {
                                    const pnl = (p.cmp - p.avgPrice) * p.qty;
                                    const pnlPerc = p.avgPrice > 0 ? ((p.cmp - p.avgPrice) / p.avgPrice) * 100 : 0;
                                    const isPositive = pnl >= 0;
                                    return (
                                    <tr key={i} className="hover:bg-[#1E222D] transition-colors group">
                                        <td className={`px-4 py-3 font-semibold text-white border-b border-[#2A2E39] ${isPositive ? 'border-l-2 border-l-[#26a69a]' : 'border-l-2 border-l-[#ef5350]'}`}>{p.symbol}</td>
                                        <td className="px-4 py-3 text-right font-mono text-gray-300 border-b border-[#2A2E39]">{p.qty}</td>
                                        <td className="px-4 py-3 text-right font-mono text-gray-300 border-b border-[#2A2E39]">₹{p.avgPrice.toFixed(2)}</td>
                                        <td className="px-4 py-3 text-right font-mono text-gray-300 border-b border-[#2A2E39]">
                                             <span className="inline-block rounded px-1 transition-all">₹{p.cmp.toFixed(2)}</span>
                                        </td>
                                        <td className={`px-4 py-3 text-right font-mono font-medium border-b border-[#2A2E39] ${isPositive ? 'text-[#26a69a]' : 'text-[#ef5350]'}`}>
                                            {isPositive ? '+' : ''}{pnl.toLocaleString('en-IN', {minimumFractionDigits: 2, maximumFractionDigits:2})}
                                        </td>
                                        <td className={`px-4 py-3 text-right font-mono font-medium border-b border-[#2A2E39] ${isPositive ? 'text-[#26a69a]' : 'text-[#ef5350]'}`}>
                                            {isPositive ? '+' : ''}{pnlPerc.toFixed(2)}%
                                        </td>
                                        <td className="px-4 py-3 text-center border-b border-[#2A2E39]">
                                            <span className={`text-[10px] uppercase font-bold border px-2 py-0.5 rounded ${getSignalStyle(p.signal)}`}>
                                                {p.signal}
                                            </span>
                                        </td>
                                        <td className="px-4 py-3 border-b border-[#2A2E39] border-r border-r-transparent">
                                            <div className="flex gap-2 justify-center">
                                                <button 
                                                  onClick={() => handleBuyMore(p.symbol, p.cmp)}
                                                  className="bg-[#2196F3]/10 hover:bg-[#2196F3]/20 border border-[#2196F3]/30 text-[#2196F3] text-[10px] font-bold px-3 py-1 rounded transition-all uppercase active:scale-95"
                                                >
                                                     Buy More (+10)
                                                </button>
                                                <button 
                                                  onClick={() => handleSellOne(p.symbol, p.cmp)}
                                                  className="bg-[#ef5350]/10 hover:bg-[#ef5350]/20 border border-[#ef5350]/30 text-[#ef5350] text-[10px] font-bold px-3 py-1 rounded transition-all uppercase active:scale-95"
                                                >
                                                     Sell (-10)
                                                </button>
                                            </div>
                                        </td>
                                    </tr>
                                )})}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>

            {/* Bottom Charts row */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 flex-grow min-h-[300px]">
                <div className="bg-[#131722] border border-[#2A2E39] rounded-lg p-5 flex flex-col">
                    <h3 className="text-[10px] uppercase tracking-[2px] font-bold text-gray-400 mb-6 font-semibold">SECTOR BOOK ALLOCATION</h3>
                    <div className="flex-grow flex flex-col md:flex-row items-center justify-around gap-6">
                        <div className="h-44 w-44 relative flex items-center justify-center shrink-0">
                             <SVGDonut 
                                data={sectors}
                                colors={COLORS}
                             />
                             <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                                 <span className="text-gray-400 text-xs uppercase tracking-wider">Allocated</span>
                                 <span className="text-white font-mono font-bold text-xl">{positions.length > 0 ? '100%' : '0%'}</span>
                             </div>
                        </div>
                        <div className="flex flex-col gap-3 flex-1 w-full">
                            {sectors.map((s, i) => (
                                <div key={i} className="flex flex-col gap-1">
                                    <div className="flex justify-between items-center text-xs">
                                        <div className="flex items-center gap-2">
                                            <div className="w-2.5 h-2.5 rounded-full shadow-sm shadow-black" style={{backgroundColor: COLORS[i % COLORS.length]}}></div>
                                            <span className="font-semibold text-gray-300">{s.label}</span>
                                        </div>
                                        <span className="font-mono text-white font-bold">{s.value}%</span>
                                    </div>
                                    <div className="w-full h-1.5 bg-[#1E222D] rounded-full overflow-hidden">
                                        <div className="h-full rounded-full transition-all duration-1000" style={{backgroundColor: COLORS[i % COLORS.length], width: `${s.value}%`}}></div>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>

            </div>

            {/* 📜 Quant Digital Transaction Ledger */}
            <div className="bg-[#131722] border border-[#2A2E39] rounded-lg p-5">
                <div className="flex justify-between items-center mb-4 border-b border-[#2A2E39] pb-3">
                     <div className="flex flex-col">
                         <h3 className="text-[10px] uppercase tracking-[2.5px] font-bold text-gray-400">Transaction Fill Ledger</h3>
                         <span className="text-[10px] text-gray-500 mt-0.5">Auditable real-time fill logs for the active trading session</span>
                     </div>
                     <span className="text-[10px] bg-[#2196F3]/10 border border-[#2196F3]/20 text-[#2196F3] font-bold font-mono px-2 py-1 rounded">
                          Logs recorded: {trades ? trades.length : 0} orders
                     </span>
                </div>

                {!trades || trades.length === 0 ? (
                    <div className="p-8 text-center text-gray-500 text-xs border border-dashed border-[#2A2E39] rounded-lg">
                        No transactions found in this session. Execute buy/sell orders in the terminal to see live fills here!
                    </div>
                ) : (
                    <div className="overflow-x-auto custom-scrollbar max-h-96">
                        <table className="w-full text-left text-xs text-[#D1D4DC] border-separate border-spacing-0">
                            <thead className="text-[10px] uppercase bg-[#1E222D] text-gray-400 tracking-wider">
                                <tr>
                                    <th className="px-4 py-2.5 rounded-tl border-t border-l border-b border-[#2A2E39]">Order ID</th>
                                    <th className="px-4 py-2.5 border-t border-b border-[#2A2E39]">Symbol</th>
                                    <th className="px-4 py-2.5 text-center border-t border-b border-[#2A2E39]">Type</th>
                                    <th className="px-4 py-2.5 text-right border-t border-b border-[#2A2E39]">Qty</th>
                                    <th className="px-4 py-2.5 text-right border-t border-b border-[#2A2E39]">Fill Price</th>
                                    <th className="px-4 py-2.5 border-t border-b border-[#2A2E39]">Time Completed</th>
                                    <th className="px-4 py-2.5 text-center border-t border-b border-[#2A2E39]">Product</th>
                                    <th className="px-4 py-2.5 rounded-tr text-center border-t border-r border-b border-[#2A2E39]">Status</th>
                                </tr>
                            </thead>
                            <tbody>
                                {trades.map((t, idx) => (
                                    <tr key={idx} className="hover:bg-[#1E222D]/60 transition-colors border-b border-[#2A2E39]/30">
                                        <td className="px-4 py-2.5 font-mono text-gray-400 border-b border-[#2A2E39]/30 border-l border-[#2A2E39]/20">{t.id}</td>
                                        <td className="px-4 py-2.5 font-bold text-white border-b border-[#2A2E39]/30">{t.symbol}</td>
                                        <td className="px-4 py-2.5 text-center border-b border-[#2A2E39]/30">
                                            <span className={`text-[9px] px-2 py-0.5 rounded-full font-bold uppercase ${
                                                t.type === 'BUY' 
                                                  ? 'bg-[#26a69a]/15 text-[#26a69a] border border-[#26a69a]/20' 
                                                  : 'bg-[#ef5350]/15 text-[#ef5350] border border-[#ef5350]/20'
                                            }`}>
                                                {t.type}
                                            </span>
                                        </td>
                                        <td className="px-4 py-2.5 text-right font-mono text-gray-300 border-b border-[#2A2E39]/30">{t.qty}</td>
                                        <td className="px-4 py-2.5 text-right font-mono text-white font-semibold border-b border-[#2A2E39]/30">₹{t.price.toLocaleString('en-IN', {minimumFractionDigits: 2})}</td>
                                        <td className="px-4 py-2.5 font-mono text-gray-400 border-b border-[#2A2E39]/30">{t.time}</td>
                                        <td className="px-4 py-2.5 text-center font-mono border-b border-[#2A2E39]/30">
                                            <span className="bg-gray-800/80 text-gray-400 px-1.5 py-0.5 rounded text-[9px] border border-white/5 font-bold">{t.product}</span>
                                        </td>
                                        <td className="px-4 py-2.5 text-center border-b border-[#2A2E39]/30 border-r border-[#2A2E39]/20">
                                            <span className="text-[#26a69a] text-[9px] font-bold flex items-center justify-center gap-1">
                                                 <span className="w-1.5 h-1.5 rounded-full bg-[#26a69a]"></span> Fills Complete
                                            </span>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>

        </div>
    );
};
