/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useState, useEffect } from 'react';
import { AppState, Position, ExecutedTrade } from './types';
import { Dashboard } from './components/Dashboard';
import { PortfolioTracker } from './components/PortfolioTracker';
import { ZerodhaSettings } from './components/ZerodhaSettings';
import { AlertsPanel } from './components/AlertsPanel';
import { LayoutDashboard, Briefcase, BellRing, Settings as SettingsIcon, LineChart, Info, X, Menu, Wifi, Clock, Activity } from 'lucide-react';
import { motion, AnimatePresence } from 'motion/react';
import { useWebSocket } from './services/useWebSocket';
import { useBackendStatus } from './services/useBackendData';

export default function App() {
  const [state, setState] = useState<AppState>({
    selectedSymbol: 'RELIANCE.NS',
    view: 'dashboard'
  });
  const [toast, setToast] = useState<{message: string, type: 'info' | 'success'} | null>(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);

  // --- Real-time diagnostics state ---
  const [isKiteConnected, setIsKiteConnected] = useState(true);
  const [currentTime, setCurrentTime] = useState<string>('');
  const [latency, setLatency] = useState<number>(12);

  useEffect(() => {
    const updateTime = () => {
      const now = new Date();
      const timeStr = now.toLocaleTimeString('en-IN', { hour12: true });
      setCurrentTime(`${timeStr} IST`);
    };
    updateTime();
    const clockTimer = setInterval(updateTime, 1000);

    const latencyTimer = setInterval(() => {
      setLatency(prev => {
        const drift = Math.random() > 0.5 ? 1 : -1;
        const nextLat = prev + drift;
        return nextLat >= 8 && nextLat <= 18 ? nextLat : prev;
      });
    }, 3000);

    return () => {
      clearInterval(clockTimer);
      clearInterval(latencyTimer);
    };
  }, []);

  // --- Real Portfolio Ledger State ---
  const [cash, setCash] = useState<number>(1450000); // 14.5 Lakhs virtual trade cash
  const [positions, setPositions] = useState<Position[]>([
    { symbol: 'RELIANCE', qty: 50, avgPrice: 2800, cmp: 2950.20, todayPnL: 850, signal: 'BUY' },
    { symbol: 'TCS', qty: 10, avgPrice: 3950, cmp: 3890.10, todayPnL: -120, signal: 'HOLD' },
    { symbol: 'INFY', qty: 30, avgPrice: 1600, cmp: 1685.30, todayPnL: 340, signal: 'BUY' },
    { symbol: 'HDFCBANK', qty: 40, avgPrice: 1420, cmp: 1510.50, todayPnL: 210, signal: 'BUY' },
    { symbol: 'ITC', qty: 100, avgPrice: 410, cmp: 435.80, todayPnL: 560, signal: 'SELL' }
  ]);

  const [trades, setTrades] = useState<ExecutedTrade[]>([
    { id: 'TXR-9041a', symbol: 'RELIANCE', type: 'BUY', qty: 50, product: 'MIS', price: 2800.00, time: new Date(Date.now() - 3600000 * 2).toISOString(), status: 'FILLED' },
    { id: 'TXR-8340c', symbol: 'TCS', type: 'BUY', qty: 10, product: 'MIS', price: 3950.00, time: new Date(Date.now() - 3600000 * 5).toISOString(), status: 'FILLED' },
    { id: 'TXR-7241z', symbol: 'ITC', type: 'SELL', qty: 100, product: 'CNC', price: 410.00, time: new Date(Date.now() - 3600000 * 24).toISOString(), status: 'FILLED' }
  ]);

  const [alerts, setAlerts] = useState([
    { id: 1, symbol: 'RELIANCE', condition: 'Crosses Above', target: 3000, current: 2950.20, status: 'Active' as const },
    { id: 2, symbol: 'TCS', condition: 'Crosses Below', target: 3800, current: 3790.10, status: 'Triggered' as const },
    { id: 3, symbol: 'INFY', condition: '% Change Up', target: 5, current: 2.1, status: 'Active' as const },
    { id: 4, symbol: 'HDFCBANK', condition: 'Crosses Above', target: 1550, current: 1510.50, status: 'Active' as const }
  ]);

  // Preferences Toggles
  const [isOneClick, setIsOneClick] = useState(true);
  const [isAutoRisk, setIsAutoRisk] = useState(true);
  const [isStreaming, setIsStreaming] = useState(true);
  const [isSoundEnabled, setIsSoundEnabled] = useState(true);
  const [isOrderPush, setIsOrderPush] = useState(true);

  // Common notification helper
  const notify = (message: string, type: 'info' | 'success') => {
    setToast({ message, type });
    if (type === 'success') {
      playCleanSound('success');
    } else {
      playCleanSound('trade');
    }
  };

  // --- Real-time Stock CMP Tracker ---
  const [stockPrices, setStockPrices] = useState<Record<string, { price: number, change: number }>>({
    RELIANCE: { price: 2950.20, change: 1.2 },
    TCS: { price: 3890.10, change: -0.4 },
    INFY: { price: 1685.30, change: 2.5 },
    HDFCBANK: { price: 1510.50, change: 0.8 },
    ITC: { price: 435.80, change: 0.3 },
    WIPRO: { price: 485.40, change: -1.1 },
    NIFTY_50: { price: 22960.20, change: 0.48 },
    SENSEX: { price: 75410.50, change: 0.39 },
    BANKNIFTY: { price: 48950.40, change: 0.62 }
  });

  // --- Backend Live Integrations ---
  const { prices: wsPrices, connected: wsConnected, zerodha: wsZerodha, latestCandles } = useWebSocket(stockPrices);
  const { online: backendOnline } = useBackendStatus();

  // Polyfill synthesis/Web Audio chimes
  const playCleanSound = (type: 'trade' | 'alert' | 'error' | 'success') => {
    if (!isSoundEnabled) return;
    try {
      const AudioContextClass = window.AudioContext || (window as any).webkitAudioContext;
      if (!AudioContextClass) return;
      const ctx = new AudioContextClass();
      
      if (type === 'trade') {
        // High quick digital chime
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(587.33, ctx.currentTime); // D5
        osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.1); // A5
        gain.gain.setValueAtTime(0.12, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.2);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start();
        osc.stop(ctx.currentTime + 0.2);
      } else if (type === 'alert') {
        // Double-ping radar beep
        const notes = [783.99, 783.99]; // G5, G5
        notes.forEach((freq, i) => {
          const osc = ctx.createOscillator();
          const gain = ctx.createGain();
          osc.type = 'sine';
          osc.frequency.setValueAtTime(freq, ctx.currentTime + i * 0.12);
          gain.gain.setValueAtTime(0.1, ctx.currentTime + i * 0.12);
          gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + i * 0.12 + 0.2);
          osc.connect(gain);
          gain.connect(ctx.destination);
          osc.start(ctx.currentTime + i * 0.12);
          osc.stop(ctx.currentTime + i * 0.12 + 0.21);
        });
      } else if (type === 'error') {
        // Dual flat bleep
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(146.83, ctx.currentTime); // D3
        osc.frequency.setValueAtTime(130.81, ctx.currentTime + 0.08); // C3
        gain.gain.setValueAtTime(0.12, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.2);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start();
        osc.stop(ctx.currentTime + 0.2);
      } else if (type === 'success') {
        // Quick major scale cascade
        const notes = [523.25, 659.25, 783.99, 1046.50]; // C5, E5, G5, C6
        notes.forEach((freq, i) => {
          const osc = ctx.createOscillator();
          const gain = ctx.createGain();
          osc.type = 'sine';
          osc.frequency.setValueAtTime(freq, ctx.currentTime + i * 0.06);
          gain.gain.setValueAtTime(0.07, ctx.currentTime + i * 0.06);
          gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + i * 0.06 + 0.18);
          osc.connect(gain);
          gain.connect(ctx.destination);
          osc.start(ctx.currentTime + i * 0.06);
          osc.stop(ctx.currentTime + i * 0.06 + 0.2);
        });
      }
    } catch (e) {
      console.warn("AudioContext init blocked by browser rules or permissions:", e);
    }
  };

  // Live market price loop (Simulation drift when websocket is offline)
  useEffect(() => {
    if (!isStreaming || wsConnected) return;
    const interval = setInterval(() => {
      setStockPrices(prev => {
        const next = { ...prev };
        Object.keys(next).forEach(sym => {
          const current = next[sym].price;
          // Clean drift volatility (max 0.15% change per tick)
          const drift = (Math.random() - 0.5) * 0.0015;
          const nextPrice = Number((current * (1 + drift)).toFixed(2));
          
          const bases: Record<string, number> = { NIFTY_50: 22850, SENSEX: 75100, BANKNIFTY: 48600, RELIANCE: 2915, TCS: 3905, INFY: 1644, HDFCBANK: 1498, ITC: 434, WIPRO: 490 };
          const base = bases[sym] || current;
          const chg = Number((((nextPrice - base) / base) * 100).toFixed(2));
          next[sym] = { price: nextPrice, change: chg };
        });
        return next;
      });
    }, 2500);

    return () => clearInterval(interval);
  }, [isStreaming, wsConnected]);

  // Sync websocket prices to stockPrices state:
  useEffect(() => {
    if (wsConnected && Object.keys(wsPrices).length > 0) {
      const converted: Record<string, { price: number, change: number }> = {};
      Object.entries(wsPrices).forEach(([sym, data]) => {
        const cleanSym = sym === 'NIFTY' ? 'NIFTY_50' : sym;
        converted[cleanSym] = { price: data.price, change: data.pct };
      });
      setStockPrices(prev => ({
        ...prev,
        ...converted
      }));
      setIsKiteConnected(wsZerodha);
    }
  }, [wsPrices, wsConnected, wsZerodha]);

  // Alert monitor hook
  useEffect(() => {
    Object.entries(stockPrices).forEach(([sym, val]) => {
      const data = val as { price: number, change: number };
      const nextPrice = data.price;
      const chg = data.change;
      setAlerts(prevAlerts => {
        let changed = false;
        const updated = prevAlerts.map(alt => {
          if (alt.symbol.toUpperCase() === sym.toUpperCase() && alt.status === 'Active') {
            let triggered = false;
            if (alt.condition === 'Crosses Above' && nextPrice >= alt.target) triggered = true;
            if (alt.condition === 'Crosses Below' && nextPrice <= alt.target) triggered = true;
            if (alt.condition === '% Change Up' && chg >= alt.target) triggered = true;
            if (alt.condition === '% Change Down' && chg <= alt.target) triggered = true;

            if (triggered) {
              setTimeout(() => {
                setToast({
                  message: `🔔 LIMIT ALERT TRIGGERED: ${sym} matches "${alt.condition} ${alt.target}"! Price: ₹${nextPrice}`,
                  type: 'info'
                });
                playCleanSound('alert');
              }, 50);
              changed = true;
              return { ...alt, status: 'Triggered' as const, current: nextPrice };
            }
          }
          if (alt.symbol.toUpperCase() === sym.toUpperCase() && alt.current !== nextPrice) {
            changed = true;
            return { ...alt, current: nextPrice };
          }
          return alt;
        });
        return changed ? updated : prevAlerts;
      });
    });
  }, [stockPrices]);

  // Auto synchronization of the holdings with prices
  useEffect(() => {
    setPositions(prev => prev.map(pos => {
      const tracker = stockPrices[pos.symbol];
      if (tracker) {
        const cmp = tracker.price;
        const pnl = (cmp - pos.avgPrice) * pos.qty;
        return {
          ...pos,
          cmp,
          todayPnL: Number(pnl.toFixed(2))
        };
      }
      return pos;
    }));
  }, [stockPrices]);



  useEffect(() => {
    if (toast) {
        const timer = setTimeout(() => setToast(null), 4000);
        return () => clearTimeout(timer);
    }
  }, [toast]);

  // Hotkey support for fast instant trades (MIS Intraday Buy/Sell)
  useEffect(() => {
      const handleKeyDown = (e: KeyboardEvent) => {
          if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
          const cleanSym = state.selectedSymbol.split('.')[0];
          const price = stockPrices[cleanSym]?.price || 1500;
          
          if (e.key.toLowerCase() === 'b') {
              notify(`Instant Hotkey BUY executed: 10 shares of ${cleanSym} at Market`, 'success');
              
              setTrades(t => [
                {
                   id: `TXR-${Math.random().toString(36).substring(2, 7)}`,
                   symbol: cleanSym,
                   type: 'BUY',
                   qty: 10,
                   product: 'MIS',
                   price,
                   time: new Date().toISOString(),
                   status: 'FILLED'
                },
                ...t
              ]);

              setPositions(prev => {
                const existing = prev.find(p => p.symbol.toUpperCase() === cleanSym.toUpperCase());
                if (existing) {
                  return prev.map(p => p.symbol.toUpperCase() === cleanSym.toUpperCase() ? { ...p, qty: p.qty + 10, avgPrice: Number(((p.avgPrice * p.qty + price * 10) / (p.qty + 10)).toFixed(2)) } : p);
                } else {
                  return [...prev, { symbol: cleanSym, qty: 10, avgPrice: price, cmp: price, todayPnL: 0, signal: 'BUY' }];
                }
              });
          } else if (e.key.toLowerCase() === 's') {
              notify(`Instant Hotkey SELL executed: 10 shares of ${cleanSym} at Market`, 'info');
              
              setTrades(t => [
                {
                   id: `TXR-${Math.random().toString(36).substring(2, 7)}`,
                   symbol: cleanSym,
                   type: 'SELL',
                   qty: 10,
                   product: 'MIS',
                   price,
                   time: new Date().toISOString(),
                   status: 'FILLED'
                },
                ...t
              ]);

              setPositions(prev => {
                const existing = prev.find(p => p.symbol.toUpperCase() === cleanSym.toUpperCase());
                if (existing && existing.qty > 10) {
                  return prev.map(p => p.symbol.toUpperCase() === cleanSym.toUpperCase() ? { ...p, qty: p.qty - 10 } : p);
                } else if (existing) {
                  return prev.filter(p => p.symbol.toUpperCase() !== cleanSym.toUpperCase());
                }
                return prev;
              });
          }
      };

      window.addEventListener('keydown', handleKeyDown);
      return () => window.removeEventListener('keydown', handleKeyDown);
  }, [state.selectedSymbol, stockPrices]);

  return (
    <div className="flex h-screen bg-[#0B0E11] text-gray-300 font-sans overflow-hidden selection:bg-[#2196F3]/30 grid-matrix-bg">
      
      {/* Toast Notification */}
      {toast && (
        <div className="fixed top-4 right-4 z-50 animate-in fade-in slide-in-from-top-4 duration-300">
            <div className={`p-4 rounded-xl border shadow-2xl backdrop-blur-md flex items-center gap-3.5 ${
                toast.type === 'success' 
                  ? 'bg-[#131722]/95 border-[#26a69a]/40 text-white shadow-[#26a69a]/5 glow-teal' 
                  : 'bg-[#131722]/95 border-[#2196F3]/40 text-white shadow-[#2196F3]/5 glow-blue'
            }`}>
                <div className={`p-2 rounded-lg ${toast.type === 'success' ? 'bg-[#26a69a]/15 text-[#26a69a]' : 'bg-[#2196F3]/15 text-[#2196F3]'}`}>
                    <Activity className="w-4 h-4 animate-pulse" />
                </div>
                <div>
                    <h4 className="text-[10px] uppercase tracking-widest text-gray-500 font-bold">System Signal</h4>
                    <span className="text-xs font-semibold text-gray-100">{toast.message}</span>
                </div>
                <button onClick={() => setToast(null)} className="ml-3 text-gray-500 hover:text-white transition-colors p-1 hover:bg-white/5 rounded-md">
                    <X className="w-3.5 h-3.5" />
                </button>
            </div>
        </div>
      )}

      {/* Sidebar Navigation */}
      <div className={`bg-[#0F121C] border-r border-[#222634] flex flex-col flex-shrink-0 transition-all duration-300 z-20 shadow-2xl ${
        isSidebarOpen 
          ? 'w-64 fixed md:relative inset-y-0 left-0 md:translate-x-0' 
          : 'w-0 -translate-x-full md:translate-x-0 md:w-18 overflow-hidden'
      }`}>
        <div className={`h-16 flex items-center ${isSidebarOpen ? 'justify-between px-6' : 'justify-center px-0'} border-b border-[#222634] bg-[#0A0D14]`}>
          <div className="flex items-center justify-center">
            <div className="p-1.5 bg-[#2196F3]/15 rounded-lg border border-[#2196F3]/30 flex-shrink-0 shadow-inner glow-blue">
              <LineChart className="w-5.5 h-5.5 text-[#2196F3] flex-shrink-0" />
            </div>
            {isSidebarOpen && (
              <span className="ml-3 font-black text-base text-white tracking-widest uppercase truncate bg-clip-text text-transparent bg-gradient-to-r from-white via-white to-gray-500">
                TradeQuant
              </span>
            )}
          </div>
          {isSidebarOpen && (
            <button 
              onClick={() => setIsSidebarOpen(false)}
              className="text-gray-500 hover:text-white p-1.5 hover:bg-white/5 rounded-lg transition-all"
              title="Collapse Sidebar"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>
        
        <nav className="flex-grow py-6 flex flex-col gap-2.5 px-3">
          {isSidebarOpen && (
             <div className="px-3 mb-2 text-[10px] font-bold text-gray-500 uppercase tracking-[3px]">Navigation</div>
          )}
          <NavItem 
            icon={<LayoutDashboard className="w-5 h-5" />} 
            label="Terminal" 
            active={state.view === 'dashboard'} 
            onClick={() => setState({...state, view: 'dashboard'})} 
            collapsed={!isSidebarOpen}
          />
          <NavItem 
            icon={<Briefcase className="w-5 h-5" />} 
            label="Portfolio" 
            active={state.view === 'portfolio'} 
            onClick={() => setState({...state, view: 'portfolio'})} 
            collapsed={!isSidebarOpen}
          />
          <NavItem 
            icon={<BellRing className="w-5 h-5" />} 
            label="Alerts" 
            active={state.view === 'alerts'} 
            onClick={() => setState({...state, view: 'alerts'})} 
            collapsed={!isSidebarOpen}
          />
        </nav>

        {/* User profile capsule in sidebar */}
        {isSidebarOpen && (
          <div className="px-4 py-4 m-3 bg-[#151926]/60 border border-[#222634] rounded-xl flex items-center gap-3">
             <div className="w-8 h-8 rounded-full bg-gradient-to-tr from-[#2196F3] to-[#9c27b0] flex items-center justify-center font-bold text-white text-xs border border-white/10 shadow-md">TQ</div>
             <div className="overflow-hidden">
                 <div className="text-xs font-bold text-white truncate">Quantum Operator</div>
                 {isKiteConnected ? (
                     <div className="text-[9px] text-[#26a69a] flex items-center gap-1 font-semibold">
                          <span className="w-1.5 h-1.5 rounded-full bg-[#26a69a] animate-pulse"></span>
                          <span>Kite v3 Sync Active</span>
                     </div>
                 ) : (
                     <div className="text-[9px] text-gray-500 flex items-center gap-1 font-semibold">
                          <span className="w-1.5 h-1.5 rounded-full bg-gray-500"></span>
                          <span>Simulation Mode</span>
                     </div>
                 )}
             </div>
          </div>
        )}

        <div className="p-3 border-t border-[#222634] bg-[#0A0D14]/50">
          <NavItem 
            icon={<SettingsIcon className="w-5 h-5" />} 
            label="Preferences" 
            active={state.view === 'settings'} 
            onClick={() => setState({...state, view: 'settings'})} 
            collapsed={!isSidebarOpen}
          />
        </div>
      </div>

      {/* Main Content Area */}
      <div className="flex-grow flex flex-col overflow-hidden bg-[#07090D] relative">
        
        {/* Top Control Bar (Marquee & Latency Stats) */}
        <div className="h-16 flex-shrink-0 flex items-center justify-between border-b border-[#1E222D] bg-[#0F121C]/80 backdrop-blur px-6 z-10">
          <div className="flex items-center gap-4 flex-grow overflow-hidden mr-4">
            {!isSidebarOpen && (
              <button 
                onClick={() => setIsSidebarOpen(true)}
                className="bg-[#151926] hover:bg-[#1E222D] border border-[#222634] text-gray-300 hover:text-white p-2 rounded-lg shadow-lg flex items-center justify-center transition-all duration-200 active:scale-95 border-b-2 border-b-[#2196F3] mr-2 glow-blue"
                title="Open Navigation"
              >
                <Menu className="w-4 h-4 text-[#2196F3]" />
              </button>
            )}
            
            {/* Horizontal Running Indices Ticker Tape */}
            <div className="hidden lg:flex items-center gap-6 overflow-hidden max-w-4xl text-[11px] font-mono select-none">
              <span className="text-gray-500 font-bold tracking-wider shrink-0 uppercase border-r border-[#2A2E39] pr-4">Market Tapes</span>
              <div className="flex items-center gap-6 animate-in fade-in duration-1000 overflow-x-auto hide-scrollbar scroll-smooth">
                 {(Object.entries(stockPrices) as [string, { price: number, change: number }][]).map(([sym, item]) => {
                     const isUp = item.change >= 0;
                     const cleanSym = sym.replace('_', ' ');
                     return (
                         <div 
                             key={sym} 
                             className="flex items-center gap-1.5 shrink-0 hover:bg-white/5 px-2 py-0.5 rounded transition-all cursor-pointer" 
                             onClick={() => {
                                 if (['NIFTY_50', 'SENSEX', 'BANKNIFTY'].includes(sym)) {
                                     notify(`Viewing simulated market performance for index ${cleanSym}`, 'info');
                                 } else {
                                     setState(s => ({ ...s, selectedSymbol: `${sym}.NS`, view: 'dashboard' }));
                                     notify(`Focused workspace chart on ${sym}`, 'success');
                                 }
                             }}
                         >
                             <span className="text-gray-400 font-bold">{cleanSym}:</span>
                             <span className={`font-bold ${isUp ? 'text-[#26a69a]' : 'text-[#ef5350]'}`}>
                                 ₹{item.price.toLocaleString('en-IN', {minimumFractionDigits: 2, maximumFractionDigits: 2})}
                             </span>
                             <span className={`text-[9px] px-1 rounded font-bold ${isUp ? 'bg-[#26a69a]/10 text-[#26a69a]' : 'bg-[#ef5350]/10 text-[#ef5350]'}`}>
                                 {isUp ? '+' : ''}{item.change.toFixed(2)}%
                             </span>
                         </div>
                     );
                 })}
              </div>
            </div>
          </div>

          {/* Technical Diagnostics */}
          <div className="flex items-center gap-4 shrink-0 text-xs font-mono">
               {isKiteConnected ? (
                   <div className="hidden sm:flex items-center gap-1.5 text-gray-500 bg-[#151926] border border-[#222634] px-2.5 py-1 rounded-lg">
                       <Wifi className="w-3.5 h-3.5 text-[#26a69a] animate-pulse" />
                       <span>Kite Latency:</span>
                       <span className="text-[#26a69a] font-bold">{latency}ms</span>
                   </div>
               ) : (
                   <div className="hidden sm:flex items-center gap-1.5 text-gray-500 bg-red-500/5 border border-red-500/20 px-2.5 py-1 rounded-lg">
                       <Wifi className="w-3.5 h-3.5 text-red-500" />
                       <span>Kite Link:</span>
                       <span className="text-red-500 font-bold">OFFLINE</span>
                   </div>
               )}
               <div className="hidden sm:flex items-center gap-1.5 text-gray-500 bg-[#151926] border border-[#222634] px-2.5 py-1 rounded-lg">
                   <div className={`w-1.5 h-1.5 rounded-full ${backendOnline ? 'bg-[#26a69a] animate-pulse' : 'bg-[#ef5350]'}`} />
                   <span>AI Engine:</span>
                   <span className={`font-bold ${backendOnline ? 'text-[#26a69a]' : 'text-[#ef5350]'}`}>
                       {backendOnline ? 'ONLINE' : 'OFFLINE'}
                   </span>
               </div>
               <div className="flex items-center gap-1.5 text-gray-500 bg-[#151926] border border-[#222634] px-2.5 py-1 rounded-lg">
                   <Clock className="w-3.5 h-3.5 text-[#2196F3]" />
                   <span>Live Time:</span>
                   <span className="text-gray-300 font-bold min-w-[75px] text-center">{currentTime || '--:--:-- IST'}</span>
               </div>
          </div>
        </div>

        {/* Dynamic Transition Canvas */}
        <div className="flex-grow overflow-y-auto overflow-x-hidden p-4 md:p-6 lg:p-8 custom-scrollbar">
           <AnimatePresence mode="wait">
             <motion.div
               key={state.view}
               initial={{ opacity: 0, y: 10 }}
               animate={{ opacity: 1, y: 0 }}
               exit={{ opacity: 0, y: -10 }}
               transition={{ duration: 0.18, ease: "easeInOut" }}
               className="min-h-full w-full flex flex-col"
             >
                {state.view === 'dashboard' && (
                  <Dashboard 
                    symbol={state.selectedSymbol} 
                    setSymbol={(s) => setState({...state, selectedSymbol: s, view: 'dashboard'})} 
                    positions={positions}
                    setPositions={setPositions}
                    cash={cash}
                    setCash={setCash}
                    notify={notify}
                    stockPrices={stockPrices}
                    trades={trades}
                    setTrades={setTrades}
                    isLive={isKiteConnected}
                    latestCandles={latestCandles}
                  />
                )}
                {state.view === 'portfolio' && (
                  <PortfolioTracker 
                    positions={positions}
                    setPositions={setPositions}
                    cash={cash}
                    setCash={setCash}
                    notify={notify}
                    trades={trades}
                    setTrades={setTrades}
                  />
                )}
                {state.view === 'settings' && (
                  <ZerodhaSettings 
                    isOneClick={isOneClick}
                    setIsOneClick={setIsOneClick}
                    isAutoRisk={isAutoRisk}
                    setIsAutoRisk={setIsAutoRisk}
                    isStreaming={isStreaming}
                    setIsStreaming={setIsStreaming}
                    isSoundEnabled={isSoundEnabled}
                    setIsSoundEnabled={setIsSoundEnabled}
                    isOrderPush={isOrderPush}
                    setIsOrderPush={setIsOrderPush}
                    isKiteConnected={isKiteConnected}
                    setIsKiteConnected={setIsKiteConnected}
                    cash={cash}
                    setCash={setCash}
                    setPositions={setPositions}
                    setTrades={setTrades}
                    notify={notify}
                  />
                )}
                {state.view === 'alerts' && (
                  <AlertsPanel 
                    alerts={alerts}
                    setAlerts={setAlerts}
                    notify={notify}
                    stockPrices={stockPrices}
                  />
                )}
             </motion.div>
           </AnimatePresence>
        </div>
      </div>
    </div>
  );
}

const NavItem = ({ icon, label, active, onClick, collapsed }: { icon: React.ReactNode, label: string, active: boolean, onClick: () => void, collapsed: boolean }) => (
  <button 
    onClick={onClick}
    className={`flex items-center ${collapsed ? 'justify-center' : 'justify-start'} w-full p-2.5 rounded-xl transition-all duration-300 relative group border ${
      active 
        ? 'bg-[#2196F3]/10 border-[#2196F3]/40 text-[#2196F3] shadow-lg glow-blue font-semibold font-sans' 
        : 'text-gray-500 border-transparent hover:bg-[#1E222D]/60 hover:text-gray-200'
    }`}
    title={collapsed ? label : undefined}
  >
    {active && (
       <div className="absolute left-0 top-1/4 bottom-1/4 w-0.75 bg-[#2196F3] rounded-r"></div>
    )}
    <div className={`flex-shrink-0 transition-transform duration-300 group-hover:scale-105 ${active ? 'text-[#2196F3]' : 'text-gray-500 group-hover:text-gray-400'}`}>{icon}</div>
    {!collapsed && <span className="ml-3 font-semibold text-xs tracking-wider uppercase transition-opacity duration-300">{label}</span>}
  </button>
);
