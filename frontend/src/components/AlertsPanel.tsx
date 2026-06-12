import React, { useState } from 'react';
import { BellRing, Plus, CheckCircle2, Circle, Trash2, ShieldCheck } from 'lucide-react';

interface Alert {
    id: number;
    symbol: string;
    condition: string;
    target: number;
    current: number;
    status: 'Active' | 'Triggered';
}

interface AlertsPanelProps {
  alerts: Alert[];
  setAlerts: React.Dispatch<React.SetStateAction<Alert[]>>;
  notify: (msg: string, type: 'info' | 'success') => void;
  stockPrices?: Record<string, { price: number, change: number }>;
}

export const AlertsPanel: React.FC<AlertsPanelProps> = ({ alerts, setAlerts, notify, stockPrices }) => {
    const [symbol, setSymbol] = useState('');
    const [condition, setCondition] = useState('Crosses Above');
    const [value, setValue] = useState('');

    const handleCreate = (e: React.FormEvent) => {
        e.preventDefault();
        if (symbol && value) {
            const parsedValue = parseFloat(value);
            if (isNaN(parsedValue)) return;

            const symUpper = symbol.trim().toUpperCase();
            const currentCmp = stockPrices?.[symUpper]?.price || parsedValue * 0.98;

            setAlerts(prev => [{
                id: Date.now(),
                symbol: symUpper,
                condition,
                target: parsedValue,
                current: Number(currentCmp.toFixed(2)),
                status: 'Active'
            }, ...prev]);
            setSymbol('');
            setValue('');
            notify(`Alert setup successfully: Monitoring ${symUpper} for condition "${condition} ${parsedValue}"!`, 'success');
        }
    };

    const toggleStatus = (id: number) => {
        setAlerts(prev => prev.map(a => 
            a.id === id ? { ...a, status: a.status === 'Active' ? 'Triggered' as const : 'Active' as const } : a
        ));
        notify(`Alert state status modified.`, 'success');
    };

    const deleteAlert = (id: number) => {
        setAlerts(prev => prev.filter(a => a.id !== id));
        notify(`Alert deleted successfully.`, 'info');
    };

    return (
        <div className="flex flex-col gap-6 w-full min-h-full animate-in fade-in duration-300">
            <h2 className="text-[10px] uppercase tracking-[2px] font-bold text-gray-400 border-b border-[#2A2E39] pb-4 flex items-center gap-2">
                <BellRing className="w-3.5 h-3.5 text-[#2196F3]" /> MARKET ALERTS MANAGER
            </h2>

            {/* Top Form */}
            <div className="bg-[#131722] p-4 rounded-lg border border-[#2A2E39]">
                <form onSubmit={handleCreate} className="flex flex-col md:flex-row gap-4 items-end">
                    <div className="flex-1 w-full relative">
                        <label className="text-[10px] uppercase tracking-wider font-bold text-gray-500 mb-1.5 block">Stock Symbol</label>
                        <input 
                            type="text"
                            value={symbol}
                            onChange={e => setSymbol(e.target.value)}
                            className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-3 py-2 text-white text-sm focus:outline-none focus:border-[#2196F3] transition-colors font-semibold"
                            placeholder="e.g. RELIANCE"
                            required
                        />
                        <div className="flex gap-2 mt-1.5 flex-wrap">
                            {['RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'ITC', 'WIPRO'].map(shortcut => (
                                <button 
                                    key={shortcut}
                                    type="button"
                                    onClick={() => setSymbol(shortcut)}
                                    className="px-2 py-0.5 rounded text-[9px] uppercase font-bold tracking-wider font-mono bg-[#1E222D]/75 border border-[#2A2E39] text-gray-400 hover:text-white hover:border-[#2196F3] transition-all cursor-pointer"
                                >
                                    +{shortcut}
                                </button>
                            ))}
                        </div>
                    </div>
                    <div className="flex-1 w-full relative">
                        <label className="text-[10px] uppercase tracking-wider font-bold text-gray-500 mb-1.5 block">Trigger Condition</label>
                        <select 
                            value={condition}
                            onChange={e => setCondition(e.target.value)}
                            className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-3 py-2 text-white text-sm focus:outline-none focus:border-[#2196F3] transition-colors appearance-none cursor-pointer"
                        >
                            <option>Crosses Above</option>
                            <option>Crosses Below</option>
                            <option>% Change Up</option>
                            <option>% Change Down</option>
                        </select>
                    </div>
                    <div className="flex-1 w-full relative">
                        <label className="text-[10px] uppercase tracking-wider font-bold text-gray-500 mb-1.5 block">Trigger Value (₹ / %)</label>
                        <input 
                            type="number"
                            step="any"
                            value={value}
                            onChange={e => setValue(e.target.value)}
                            className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-3 py-2 text-white text-sm focus:outline-none focus:border-[#2196F3] transition-colors font-mono"
                            placeholder="e.g. 3000"
                            required
                        />
                    </div>
                    <button type="submit" className="bg-[#2196F3]/10 hover:bg-[#2196F3]/20 border border-[#2196F3]/30 text-[#2196F3] font-bold px-6 py-2 rounded transition-colors hidden md:flex items-center gap-2 h-[38px] active:scale-97">
                        <Plus className="w-4 h-4" /> ADD LIMIT ALERT
                    </button>
                    <button type="submit" className="w-full bg-[#2196F3] text-white font-bold py-2 rounded transition-colors md:hidden active:scale-97">
                         ADD ALERT
                    </button>
                </form>
            </div>

            {/* List */}
            <div className="bg-[#131722] border border-[#2A2E39] rounded-lg">
                <div className="p-4 border-b border-[#2A2E39] flex justify-between items-center bg-[#1E222D]/40">
                    <h3 className="text-[10px] uppercase tracking-[2px] font-bold text-gray-400">ACTIVE PRICE TICK ALERTS ({alerts.length})</h3>
                    <div className="text-[9px] uppercase tracking-wider font-mono font-bold text-[#26a69a] flex items-center gap-1.5 bg-[#26a69a]/10 px-2 py-1 rounded border border-[#26a69a]/20">
                         <ShieldCheck className="w-3.5 h-3.5" /> Background Scanner Active
                    </div>
                </div>

                <div className="overflow-x-auto custom-scrollbar">
                    <table className="w-full text-left text-sm text-[#D1D4DC]">
                        <thead className="text-[10px] uppercase bg-[#1E222D] text-gray-400 tracking-wider">
                            <tr>
                                <th className="px-6 py-3">Stock</th>
                                <th className="px-6 py-3">Trigger Condition</th>
                                <th className="px-6 py-3 text-right">Target Level</th>
                                <th className="px-6 py-3 text-right">Last Price Tick</th>
                                <th className="px-6 py-3 text-center">Status</th>
                                <th className="px-6 py-3 text-right">Actions</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-[#2A2E39]/45">
                            {alerts.map((a) => {
                                const isActive = a.status === 'Active';
                                return (
                                <tr key={a.id} className="hover:bg-[#1E222D]/60 transition-colors">
                                    <td className="px-6 py-4 font-semibold text-white">{a.symbol}</td>
                                    <td className="px-6 py-4 text-xs font-mono text-gray-400">{a.condition}</td>
                                    <td className="px-6 py-4 text-right font-mono text-white font-bold">
                                        {a.condition.includes('%') ? `${a.target}%` : `₹${a.target.toLocaleString('en-IN', {minimumFractionDigits:1})}`}
                                    </td>
                                    <td className="px-6 py-4 text-right font-mono text-gray-400">
                                        ₹{a.current.toLocaleString('en-IN', {minimumFractionDigits:1})}
                                    </td>
                                    <td className="px-6 py-4">
                                        <div className="flex justify-center">
                                            <button 
                                                onClick={() => toggleStatus(a.id)}
                                                className={`px-2 py-0.5 rounded-full text-[9px] font-black tracking-wider uppercase flex items-center gap-1 transition-all ${
                                                    isActive 
                                                    ? 'bg-blue-500/10 text-blue-400 border border-blue-500/20' 
                                                    : 'bg-[#26a69a]/10 text-[#26a69a] border border-[#26a69a]/20'
                                                }`}
                                            >
                                                {isActive ? (
                                                    <>
                                                        <Circle className="w-2 h-2 fill-blue-400" />
                                                        <span>ACTIVE SCAN</span>
                                                    </>
                                                ) : (
                                                    <>
                                                        <CheckCircle2 className="w-2.5 h-2.5 fill-[#26a69a] text-[#131722]" />
                                                        <span>TRIGGERED</span>
                                                    </>
                                                )}
                                            </button>
                                        </div>
                                    </td>
                                    <td className="px-6 py-4 text-right">
                                        <button 
                                            onClick={() => deleteAlert(a.id)}
                                            className="text-gray-500 hover:text-[#ef5350] hover:bg-[#ef5350]/15 p-1.5 rounded transition-all active:scale-95"
                                            title="Delete Alert"
                                        >
                                            <Trash2 className="w-4 h-4" />
                                        </button>
                                    </td>
                                </tr>
                            )})}
                            {alerts.length === 0 && (
                                <tr>
                                    <td colSpan={6} className="px-6 py-10 text-center text-gray-500 text-xs">
                                        No active price level triggers found. Use the editor form above to add custom scans!
                                    </td>
                                </tr>
                            )}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    );
};
