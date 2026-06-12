import React, { useState, useEffect, useMemo, useRef } from 'react';
import { ChartPanel } from './ChartPanel';
import { SignalPanel } from './SignalPanel';
import { generateSimulationData } from '../data/simulation';
import { computeIndicators, generateSignal } from '../utils/technicalAnalysis';
import { useOHLCV, useSignal, useBackendStatus, useIndices, useWatchlist } from '../services/useBackendData';
import { Search, TrendingUp, TrendingDown, Activity, Clock, PenTool, Type, Square, Minus, Columns, X, Activity as ActivityIcon, Sparkles } from 'lucide-react';
import { Candle, Position, ExecutedTrade } from '../types';

const MARKET_INDICES = ['NIFTY 50', 'SENSEX', 'BANKNIFTY'];
const POPULAR_STOCKS = ['RELIANCE.NS', 'TCS.NS', 'INFY.NS', 'HDFCBANK.NS', 'WIPRO.NS', 'ITC.NS'];

interface DashboardProps {
    symbol: string;
    setSymbol: (s: string) => void;
    positions: Position[];
    setPositions: React.Dispatch<React.SetStateAction<Position[]>>;
    cash: number;
    setCash: React.Dispatch<React.SetStateAction<number>>;
    notify: (msg: string, type: 'info' | 'success') => void;
    stockPrices: Record<string, { price: number, change: number }>;
    trades: ExecutedTrade[];
    setTrades: React.Dispatch<React.SetStateAction<ExecutedTrade[]>>;
    isLive?: boolean;
    latestCandles?: Record<string, any>;
}

// Sparkline component with fill
const Sparkline = ({ data, color, width = 60, height = 28 }: { data: number[], color: string, width?: number, height?: number }) => {
    if (data.length === 0) return null;
    const min = Math.min(...data);
    const max = Math.max(...data);
    const range = max - min || 1;
    
    // Create path points
    const points = data.map((d, i) => `${(i / (data.length - 1)) * width},${height - ((d - min) / range) * height}`);
    
    // Path for the line
    const linePath = `M ${points.join(' L ')}`;
    
    // Path for the fill (close the area)
    const fillPath = `${linePath} L ${width},${height} L 0,${height} Z`;
    
    return (
        <svg width={width} height={height} className="overflow-visible">
            <path d={fillPath} fill={color} fillOpacity="0.15" />
            <path d={linePath} fill="none" stroke={color} strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
    );
};

// Animated Number Component
const AnimatedNumber = ({ value, format = 'currency' }: { value: number, format?: 'currency' | 'percent' }) => {
    const prevRef = useRef(value);
    const [flashClass, setFlashClass] = useState('');

    useEffect(() => {
        if (value > prevRef.current) {
            setFlashClass('text-green-400 bg-green-500/20');
        } else if (value < prevRef.current) {
            setFlashClass('text-red-400 bg-red-500/20');
        }
        const timer = setTimeout(() => setFlashClass(''), 500);
        prevRef.current = value;
        return () => clearTimeout(timer);
    }, [value]);

    return (
        <span className={`transition-all duration-300 px-1 rounded ${flashClass}`}>
            {format === 'currency' ? `₹${value.toLocaleString('en-IN', {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : `${value.toFixed(2)}%`}
        </span>
    );
};

export const Dashboard: React.FC<DashboardProps> = ({ 
    symbol, 
    setSymbol, 
    positions, 
    setPositions, 
    cash, 
    setCash, 
    notify, 
    stockPrices,
    trades,
    setTrades,
    isLive = false,
    latestCandles
}) => {
    const [timeframe, setTimeframe] = useState('6M');
    const [candleInterval, setCandleInterval] = useState('1day');
    const [searchQuery, setSearchQuery] = useState('');
    const [tick, setTick] = useState(0);
    const [isLoading, setIsLoading] = useState(false);
    const [isWatchlistOpen, setIsWatchlistOpen] = useState(true);
    const [isSignalPanelOpen, setIsSignalPanelOpen] = useState(true);

    useEffect(() => {
        setIsLoading(true);
        const timer = setTimeout(() => setIsLoading(false), 400); // simulate loading symbol data
        return () => clearTimeout(timer);
    }, [symbol]);

    useEffect(() => {
        const interval = setInterval(() => setTick(t => t + 1), 2000);
        return () => clearInterval(interval);
    }, []);

    // Full data for selected symbol from backend (with simulation fallback)
    const { candles: data, isLive: dataIsLive } = useOHLCV(symbol, candleInterval, latestCandles);
    const indicators = useMemo(() => computeIndicators(data), [data]);
    const { signal, isLive: signalIsLive, backendSignal } = useSignal(symbol, data, '15min');
    const { online: backendOnline } = useBackendStatus();

    const realIndices = useIndices();
    const realWatchlist = useWatchlist();

    const indicesData = useMemo(() => {
        if (realIndices && Object.keys(realIndices).length > 0) {
            const items = Object.values(realIndices).map((idx: any) => ({
                symbol: idx.name,
                price: idx.price,
                change: idx.pct,
                history: idx.sparkline || []
            }));
            // Merge WebSocket prices for real-time speed (250ms vs 3s REST)
            return items.map(item => {
                // Match e.g. "NIFTY 50" -> "NIFTY_50", "SENSEX" -> "SENSEX"
                const wsKey = Object.keys(stockPrices).find(k =>
                    item.symbol.replace(/\s+/g, '_').toUpperCase() === k.toUpperCase() ||
                    item.symbol.split(' ')[0].toUpperCase() === k.split('_')[0].toUpperCase()
                );
                if (wsKey && stockPrices[wsKey]) {
                    return { ...item, price: stockPrices[wsKey].price, change: stockPrices[wsKey].change };
                }
                return item;
            });
        }
        // Fallback to simulation while loading
        return MARKET_INDICES.map(idx => {
            const d = generateSimulationData(idx, 30);
            const close = d[d.length - 1].close * (1 + (Math.random() - 0.5) * 0.001);
            const prev = d[d.length - 2].close;
            return { symbol: idx, price: close, change: ((close - prev) / prev) * 100, history: d.map(x => x.close) };
        });
    }, [realIndices, tick, stockPrices]);

    const watchlistData = useMemo(() => {
        if (realWatchlist && realWatchlist.length > 0) {
            const items = realWatchlist.map((w: any) => ({
                symbol: w.symbol,
                price: w.price,
                change: w.pct,
                history: w.sparkline || []
            }));
            // Merge WebSocket prices for real-time speed (250ms vs 3s REST)
            return items.map(item => {
                const clean = item.symbol.split('.')[0].toUpperCase();
                const wsKey = Object.keys(stockPrices).find(k => k.toUpperCase() === clean);
                if (wsKey && stockPrices[wsKey]) {
                    return { ...item, price: stockPrices[wsKey].price, change: stockPrices[wsKey].change };
                }
                return item;
            });
        }
        // Fallback to simulation while loading
        return POPULAR_STOCKS.map(st => {
            const clean = st.split('.')[0];
            const d = generateSimulationData(st, 10);
            const price = stockPrices[clean]?.price ?? d[d.length - 1].close;
            const change = stockPrices[clean]?.change ?? (((price - d[d.length - 2].close) / d[d.length - 2].close) * 100);
            return { symbol: st, price, change, history: [...d.slice(0, d.length - 1).map(x => x.close), price] };
        });
    }, [realWatchlist, stockPrices]);

    // Handle search filtering
    const filteredWatchlist = watchlistData.filter(s => s.symbol.toLowerCase().includes(searchQuery.toLowerCase()));

    const latestPrice = data[data.length - 1]?.close || 0;
    const prevPrice = data[data.length - 2]?.close || latestPrice;
    const dayChange = ((latestPrice - prevPrice) / prevPrice) * 100;

// Dashboard rendering with all fixed backticks
    return (
        <div className="flex flex-col min-h-full gap-4 animate-in fade-in duration-300">
            {/* Top Bar - Market Indices & Workspace Layout Toggles */}
            <div className="flex flex-col lg:flex-row gap-4 items-stretch lg:items-center justify-between">
                <div className="flex gap-4 overflow-x-auto hide-scrollbar flex-1">
                    {indicesData.map(idx => {
                        const isUp = idx.change >= 0;
                        return (
                            <div key={idx.symbol} 
                                 onClick={() => setSymbol(idx.symbol)}
                                 className={`bg-[#131722] border border-[#2A2E39] px-4 py-2 rounded-lg flex items-center gap-4 min-w-[240px] cursor-pointer hover:border-blue-500/50 transition-colors group relative overflow-hidden`}
                                 style={{ borderTop: `2px solid ${isUp ? '#26a69a' : '#ef5350'}` }}
                            >
                                <div className="flex flex-col flex-1">
                                    <span className="text-[10px] uppercase tracking-widest font-semibold text-gray-400 group-hover:text-gray-300">{idx.symbol}</span>
                                    <span className="font-mono text-white text-lg font-medium tracking-tight"><AnimatedNumber value={idx.price} /></span>
                                </div>
                                <div className="flex flex-col items-end">
                                    <Sparkline data={idx.history} color={isUp ? '#26a69a' : '#ef5350'} width={80} height={28} />
                                    <div className={`flex items-center gap-1 text-[11px] font-bold mt-1 ${isUp ? 'text-[#26a69a]' : 'text-[#ef5350]'}`}>
                                        {isUp ? '+' : ''}<AnimatedNumber value={idx.change} format="percent" />
                                    </div>
                                </div>
                            </div>
                        );
                    })}
                </div>

                {/* Layout Configuration Controls */}
                <div className="flex items-center gap-2 bg-[#131722] border border-[#2A2E39] px-3 py-2 rounded-lg shrink-0 justify-between md:justify-start">
                    <span className="text-[10px] uppercase font-bold text-gray-500 tracking-wider mr-2 font-mono flex items-center gap-1.5 select-none">
                        <Columns className="w-3.5 h-3.5 text-[#2196F3]" /> Layout:
                    </span>
                    <button 
                        onClick={() => setIsWatchlistOpen(prev => !prev)}
                        className={`px-3 py-1.5 rounded text-[10px] font-bold tracking-wider uppercase transition-all duration-300 border ${
                            isWatchlistOpen 
                            ? 'bg-[#2196F3]/10 border-[#2196F3]/30 text-[#2196F3]' 
                            : 'bg-[#1E222D] border-[#2A2E39] text-gray-500 hover:text-gray-300'
                        }`}
                        title="Toggle Watchlist Panel"
                    >
                        {isWatchlistOpen ? 'Hide Watchlist' : 'Show Watchlist'}
                    </button>
                    <button 
                        onClick={() => setIsSignalPanelOpen(prev => !prev)}
                        className={`px-3 py-1.5 rounded text-[10px] font-bold tracking-wider uppercase transition-all duration-300 border ${
                            isSignalPanelOpen 
                            ? 'bg-[#2196F3]/10 border-[#2196F3]/30 text-[#2196F3]' 
                            : 'bg-[#1E222D] border-[#2A2E39] text-gray-500 hover:text-gray-300'
                        }`}
                        title="Toggle AI Analyst Panel"
                    >
                        {isSignalPanelOpen ? 'Hide Analyst' : 'Show Analyst'}
                    </button>
                </div>
            </div>

            {/* Main Content Area */}
            <div className="flex flex-col lg:flex-row gap-4 lg:h-[calc(100vh-170px)] lg:min-h-[700px] flex-grow">
                
                {/* Left Side: Watchlist */}
                {isWatchlistOpen && (
                    <div className="flex flex-col w-full lg:w-72 bg-[#131722] border border-[#2A2E39] rounded-lg overflow-hidden shrink-0 shadow-lg">
                        <div className="p-3 border-b border-[#2A2E39]">
                            <div className="flex items-center justify-between mb-3">
                                <h3 className="text-[10px] uppercase font-bold text-gray-400 tracking-[2px] flex items-center gap-2">
                                    <Activity className="w-3.5 h-3.5 text-[#2196F3]" /> Watch tickers
                                </h3>
                                <div className="flex items-center gap-1.5">
                                    <span className="text-[9px] bg-[#26a69a]/10 text-[#26a69a] font-bold px-1.5 py-0.5 rounded border border-[#26a69a]/20 flex items-center gap-1">
                                        <span className="w-1 h-1 rounded-full bg-[#26a69a] animate-pulse"></span> TICK LIVE
                                    </span>
                                    <button 
                                        onClick={() => setIsWatchlistOpen(false)}
                                        className="text-gray-500 hover:text-[#ef5350] hover:bg-[#ef5350]/10 p-1 rounded transition-all active:scale-95"
                                        title="Collapse Watchlist"
                                    >
                                        <X className="w-3.5 h-3.5" />
                                    </button>
                                </div>
                            </div>
                            
                            {/* World-Class Market Breadth Indicator */}
                            <div className="mb-4 bg-[#1E222D]/60 p-2 rounded-lg border border-[#2A2E39]/40">
                                <div className="flex justify-between items-center text-[9px] uppercase tracking-wider font-bold mb-1 font-mono text-gray-500">
                                    <span className="text-[#26a69a]">67% ADV</span>
                                    <span className="text-gray-400">Breadth ratio</span>
                                    <span className="text-[#ef5350]">33% DEC</span>
                                </div>
                                <div className="w-full h-1.5 bg-[#ef5350] rounded-full overflow-hidden flex">
                                    <div className="h-full bg-[#26a69a] shadow-[0_0_5px_rgba(38,166,154,0.4)]" style={{width: '67%'}}></div>
                                    <div className="h-full bg-amber-400" style={{width: '6%'}}></div>
                                </div>
                            </div>

                            <div className="relative">
                                <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-500" />
                                <input 
                                    type="text" 
                                    value={searchQuery}
                                    onChange={(e) => setSearchQuery(e.target.value)}
                                    placeholder="Execute Instant Search..."
                                    className="w-full bg-[#1E222D] border border-[#2A2E39] focus:border-[#2196F3] rounded-lg pl-8 pr-3 py-1.5 text-xs text-[#D1D4DC] focus:outline-none transition-colors shadow-inner font-sans"
                                />
                            </div>
                        </div>
                        
                        <div className="flex-1 overflow-y-auto custom-scrollbar">
                            {filteredWatchlist.map(s => {
                                const isUp = s.change >= 0;
                                return (
                                <button 
                                    key={s.symbol}
                                    onClick={() => setSymbol(s.symbol)}
                                    className={`w-full flex items-center p-3 text-left transition-colors border-b border-[#2A2E39]/50 hover:bg-[#1E222D] ${
                                        symbol === s.symbol ? 'bg-[#1E222D] border-l-2 border-l-[#2196F3]' : 'border-l-2 border-l-transparent'
                                    }`}
                                >
                                    <div className="flex flex-col flex-1">
                                        <span className="text-sm font-semibold text-[#D1D4DC]">{s.symbol.split('.')[0]}</span>
                                        <span className="font-mono text-xs text-gray-400 mt-0.5"><AnimatedNumber value={s.price} /></span>
                                    </div>
                                    <div className="flex flex-col items-end">
                                        <Sparkline data={s.history} color={isUp ? '#26a69a' : '#ef5350'} width={60} height={28} />
                                        <span className={`text-[11px] font-mono mt-1 font-medium ${isUp ? 'text-[#26a69a]' : 'text-[#ef5350]'}`}>
                                            {isUp ? '+' : ''}{s.change.toFixed(2)}%
                                        </span>
                                    </div>
                                </button>
                            )})}
                            {filteredWatchlist.length === 0 && (
                                <div className="p-4 text-center text-gray-500 text-xs">No symbols found</div>
                            )}
                        </div>
                    </div>
                )}

                {/* Center: Chart */}
                <div className="flex-grow flex flex-col min-h-[500px] relative min-w-[320px]">
                    {isLoading ? (
                        <div className="absolute inset-0 bg-[#131722] rounded-lg border border-[#2A2E39] p-4 flex flex-col gap-4 z-10 animate-pulse">
                            <div className="w-1/3 h-6 bg-[#1E222D] rounded"></div>
                            <div className="flex-grow bg-[#1E222D] rounded"></div>
                            <div className="h-32 bg-[#1E222D] rounded"></div>
                        </div>
                    ) : null}
                    <ChartPanel 
                        symbol={symbol}
                        data={data} 
                        indicators={indicators} 
                        timeframe={timeframe} 
                        setTimeframe={setTimeframe} 
                        candleInterval={candleInterval}
                        setCandleInterval={setCandleInterval}
                    />
                </div>

                {/* Right Side: Signal Panel */}
                {isSignalPanelOpen && (
                    <div className="w-full lg:w-[300px] flex-shrink-0 relative bg-[#131722] border border-[#2A2E39] rounded-lg overflow-hidden flex flex-col">
                        {isLoading ? (
                            <div className="absolute inset-0 bg-[#131722] p-5 flex flex-col gap-6 z-10 animate-pulse">
                                 <div className="flex justify-between items-start">
                                     <div>
                                         <div className="w-24 h-6 bg-[#1E222D] rounded mb-2"></div>
                                         <div className="w-32 h-8 bg-[#1E222D] rounded mb-2"></div>
                                         <div className="w-16 h-4 bg-[#1E222D] rounded"></div>
                                     </div>
                                     <div className="w-24 h-24 rounded-full bg-[#1E222D]"></div>
                                 </div>
                                 <div className="w-1/2 h-4 bg-[#1E222D] rounded mt-4"></div>
                                 <div className="grid grid-cols-3 gap-2">
                                      <div className="h-16 bg-[#1E222D] rounded-lg"></div>
                                      <div className="h-16 bg-[#1E222D] rounded-lg"></div>
                                      <div className="h-16 bg-[#1E222D] rounded-lg"></div>
                                 </div>
                                 <div className="flex-grow space-y-3 mt-4">
                                      <div className="h-16 bg-[#1E222D] rounded-lg"></div>
                                      <div className="h-16 bg-[#1E222D] rounded-lg"></div>
                                      <div className="h-16 bg-[#1E222D] rounded-lg"></div>
                                 </div>
                            </div>
                        ) : null}
                        
                        {/* Panel Close header */}
                        <div className="p-3 border-b border-[#2A2E39] bg-[#1E222D]/40 flex items-center justify-between shrink-0">
                            <span className="text-[10px] uppercase font-bold text-gray-400 tracking-[2px]">AI ANALYST</span>
                            <button 
                                onClick={() => setIsSignalPanelOpen(false)}
                                className="text-[#ef5350] hover:text-[#ef5350] bg-red-500/10 hover:bg-red-500/20 px-2 py-1 rounded border border-red-500/20 transition-all active:scale-95 flex items-center gap-1 text-[10px] font-bold"
                                title="Collapse Analyst"
                            >
                                <X className="w-3 h-3 stroke-[2.5]" /> Close
                            </button>
                        </div>
                        
                        <div className="flex-grow overflow-y-auto custom-scrollbar">
                            {signal ? (
                                <SignalPanel 
                                    symbol={symbol} 
                                    signal={signal} 
                                    latestPrice={latestPrice} 
                                    dayChange={dayChange} 
                                    positions={positions}
                                    setPositions={setPositions}
                                    cash={cash}
                                    setCash={setCash}
                                    notify={notify}
                                    trades={trades}
                                    setTrades={setTrades}
                                    isLive={isLive}
                                />
                            ) : null}
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
};
