import React, { useState, useEffect } from 'react';
import { KeyRound, Shield, CheckCircle2, Link, Settings as SettingsIcon, Sliders, Bell, Volume2, VolumeX, Eye, EyeOff, RotateCcw, Wallet, Info, Zap, Radio } from 'lucide-react';
import { getZerodhaLoginUrl, completeZerodhaLogin, saveZerodhaKeys, fetchZerodhaKeys } from '../services/api';
interface ZerodhaSettingsProps {
  isOneClick: boolean;
  setIsOneClick: (b: boolean) => void;
  isAutoRisk: boolean;
  setIsAutoRisk: (b: boolean) => void;
  isStreaming: boolean;
  setIsStreaming: (b: boolean) => void;
  isSoundEnabled: boolean;
  setIsSoundEnabled: (b: boolean) => void;
  isOrderPush: boolean;
  setIsOrderPush: (b: boolean) => void;
  isKiteConnected: boolean;
  setIsKiteConnected: (b: boolean) => void;
  cash?: number;
  setCash?: React.Dispatch<React.SetStateAction<number>>;
  setPositions?: React.Dispatch<React.SetStateAction<any[]>>;
  setTrades?: React.Dispatch<React.SetStateAction<any[]>>;
  notify?: (msg: string, type: 'info' | 'success') => void;
}

export const ZerodhaSettings: React.FC<ZerodhaSettingsProps> = ({
  isOneClick,
  setIsOneClick,
  isAutoRisk,
  setIsAutoRisk,
  isStreaming,
  setIsStreaming,
  isSoundEnabled,
  setIsSoundEnabled,
  isOrderPush,
  setIsOrderPush,
  isKiteConnected,
  setIsKiteConnected,
  cash,
  setCash,
  setPositions,
  setTrades,
  notify
}) => {
  const [apiKey, setApiKey] = useState('');
  const [apiSecret, setApiSecret] = useState('');
  const [showApiKey, setShowApiKey] = useState(false);
  const [showApiSecret, setShowApiSecret] = useState(false);
  const [requestToken, setRequestToken] = useState('');
  const [status, setStatus] = useState<'disconnected' | 'connecting' | 'connected'>(isKiteConnected ? 'connected' : 'disconnected');

  // Broker selection state
  const [activeBroker, setActiveBroker] = useState<string>('zerodha');
  const [switchingBroker, setSwitchingBroker] = useState(false);
  const [availableBrokers, setAvailableBrokers] = useState<string[]>(['angel', 'zerodha']);

  // Angel One credentials state
  const [angelClientCode, setAngelClientCode] = useState('');
  const [angelPassword, setAngelPassword] = useState('');
  const [angelApiKey, setAngelApiKey] = useState('');
  const [angelTotpKey, setAngelTotpKey] = useState('');
  const [showAngelPassword, setShowAngelPassword] = useState(false);
  const [showAngelTotp, setShowAngelTotp] = useState(false);
  const [angelSaving, setAngelSaving] = useState(false);
  const [angelStatus, setAngelStatus] = useState<string | null>(null);
  const [angelTesting, setAngelTesting] = useState(false);

  useEffect(() => {
    setStatus(isKiteConnected ? 'connected' : 'disconnected');
  }, [isKiteConnected]);

  useEffect(() => {
    const loadKeys = async () => {
      const keys = await fetchZerodhaKeys();
      if (keys) {
        setApiKey(keys.api_key || '');
        setApiSecret(keys.api_secret || '');
      }
    };
    loadKeys();
  }, []);

  // Fetch current active broker on mount
  useEffect(() => {
    const fetchBrokerInfo = async () => {
      try {
        const res = await fetch('http://localhost:8000/settings/brokers');
        if (res.ok) {
          const data = await res.json();
          if (data.active) setActiveBroker(data.active);
          if (data.available) setAvailableBrokers(data.available);
        }
      } catch { /* Backend may be offline */ }
    };
    fetchBrokerInfo();
  }, []);

  // Switch broker handler
  const handleSwitchBroker = async (broker: string) => {
    if (broker === activeBroker || switchingBroker) return;
    setSwitchingBroker(true);
    try {
      const res = await fetch('http://localhost:8000/settings/switch-broker', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ broker }),
      });
      if (res.ok) {
        setActiveBroker(broker);
        notify?.(`Switched active broker to ${broker === 'angel' ? 'Angel One' : 'Zerodha Kite'}.`, 'success');
      } else {
        notify?.('Failed to switch broker.', 'info');
      }
    } catch {
      notify?.('Backend offline — could not switch broker.', 'info');
    } finally {
      setSwitchingBroker(false);
    }
  };

  // Angel One save handler
  const handleAngelSave = async () => {
    if (!angelClientCode || !angelPassword || !angelApiKey || !angelTotpKey) return;
    setAngelSaving(true);
    setAngelStatus(null);
    try {
      const res = await fetch('http://localhost:8000/settings/angel-keys', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          client_code: angelClientCode,
          password: angelPassword,
          api_key: angelApiKey,
          totp_key: angelTotpKey,
        }),
      });
      if (res.ok) {
        setAngelStatus('Credentials saved & connected successfully.');
        notify?.('Angel One SmartAPI credentials saved!', 'success');
      } else {
        setAngelStatus('Failed to save credentials.');
        notify?.('Failed to save Angel One credentials.', 'info');
      }
    } catch {
      setAngelStatus('Backend offline.');
      notify?.('Backend offline — could not save Angel One credentials.', 'info');
    } finally {
      setAngelSaving(false);
    }
  };

  // Angel One test connection handler
  const handleAngelTest = async () => {
    setAngelTesting(true);
    setAngelStatus(null);
    try {
      const res = await fetch('http://localhost:8000/settings/angel-status');
      if (res.ok) {
        const data = await res.json();
        setAngelStatus(data.status || data.message || 'Connection OK');
      } else {
        setAngelStatus('Connection test failed.');
      }
    } catch {
      setAngelStatus('Backend offline — cannot test connection.');
    } finally {
      setAngelTesting(false);
    }
  };

  const handleConnect = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!apiKey || !apiSecret) return;
    
    setStatus('connecting');
    const saveResult = await saveZerodhaKeys(apiKey, apiSecret);
    if (!saveResult?.success) {
      setStatus('disconnected');
      notify?.("Failed to save API keys to backend.", "info");
      return;
    }

    const result = await getZerodhaLoginUrl();
    if (result?.login_url) {
      window.open(result.login_url, '_blank');
      notify?.("Login URL opened. Please log in and paste the request_token below.", "info");
    } else {
      setStatus('disconnected');
      notify?.("Failed to get Zerodha login URL from backend.", "info");
    }
  };

  const handleCompleteLogin = async () => {
    if (!requestToken) return;
    const loginResult = await completeZerodhaLogin(requestToken);
    if (loginResult) {
      setStatus('connected');
      setIsKiteConnected(true);
      notify?.("Successfully connected to Kite Connect v3 REST API Gateways!", "success");
      setRequestToken('');
    } else {
      setStatus('disconnected');
      notify?.("Failed to complete login. Please try again.", "info");
    }
  };

  const ToggleSwitch = ({ active, onClick }: { active?: boolean; onClick?: () => void }) => (
    <button
      type="button"
      onClick={onClick}
      className={`w-9 h-5 rounded-full relative cursor-pointer transition-colors duration-200 focus:outline-none flex items-center px-[3px] border ${
        active 
          ? 'bg-[#2196F3]/20 border-[#2196F3]' 
          : 'bg-[#1E222D] border-[#2A2E39]'
      }`}
    >
      <div 
        className={`w-3 h-3 rounded-full transition-transform duration-200 ease-in-out ${
          active ? 'translate-x-4 bg-[#2196F3]' : 'translate-x-0 bg-gray-500'
        }`}
      />
    </button>
  );

  return (
    <div className="flex flex-col gap-6 max-w-2xl mx-auto min-h-full animate-in fade-in duration-300 pb-12">
        <h2 className="text-[10px] uppercase tracking-[2px] font-bold text-gray-400 border-b border-[#2A2E39] pb-4 flex items-center gap-2">
            <SettingsIcon className="w-3.5 h-3.5 text-[#2196F3]" /> PLATFORM SYSTEM PREFERENCES
        </h2>

        {/* ═══════ Broker Selector ═══════ */}
        <div className="bg-[#131722] rounded-lg border border-[#2A2E39] overflow-hidden shadow-xl shadow-black/20">
            <div className="p-4 border-b border-[#2A2E39] bg-[#1E222D] flex items-center gap-2">
                <Radio className="w-4 h-4 text-[#2196F3]" />
                <h3 className="text-[#D1D4DC] uppercase tracking-wider text-[11px] font-bold">Active Broker Selection</h3>
            </div>
            <div className="p-5">
                <p className="text-xs text-gray-400 mb-4 leading-relaxed">
                    Select your preferred broker for live data feeds and order execution. Only one broker is active at a time.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    {/* Angel One Card */}
                    <button
                        type="button"
                        onClick={() => handleSwitchBroker('angel')}
                        disabled={switchingBroker}
                        className={`relative text-left p-4 rounded-lg border-2 transition-all duration-300 cursor-pointer group ${
                            activeBroker === 'angel'
                                ? 'border-[#26a69a] bg-[#26a69a]/5 shadow-[0_0_15px_rgba(38,166,154,0.1)]'
                                : 'border-[#2A2E39] bg-[#1E222D] hover:border-[#26a69a]/40'
                        }`}
                    >
                        {activeBroker === 'angel' && (
                            <span className="absolute top-2 right-2 w-2 h-2 rounded-full bg-[#26a69a] animate-pulse" />
                        )}
                        <div className="flex items-center gap-2 mb-2">
                            <Zap className={`w-4 h-4 ${activeBroker === 'angel' ? 'text-[#26a69a]' : 'text-gray-500'}`} />
                            <span className={`text-sm font-semibold ${activeBroker === 'angel' ? 'text-[#26a69a]' : 'text-gray-300'}`}>Angel One SmartAPI</span>
                        </div>
                        <div className="text-[11px] text-gray-500 leading-relaxed">Free WebSocket · 0-Latency Data Feed</div>
                        <div className="mt-3 flex items-center gap-2">
                            <span className={`text-[9px] uppercase tracking-wider px-2 py-0.5 rounded font-mono font-bold ${
                                activeBroker === 'angel'
                                    ? 'bg-[#26a69a]/15 text-[#26a69a] border border-[#26a69a]/25'
                                    : 'bg-[#1E222D] text-gray-500 border border-[#2A2E39]'
                            }`}>
                                0ms latency
                            </span>
                            {activeBroker === 'angel' && (
                                <span className="text-[9px] uppercase tracking-wider px-2 py-0.5 rounded font-mono font-bold bg-[#26a69a]/15 text-[#26a69a] border border-[#26a69a]/25">
                                    Active
                                </span>
                            )}
                        </div>
                    </button>

                    {/* Zerodha Card */}
                    <button
                        type="button"
                        onClick={() => handleSwitchBroker('zerodha')}
                        disabled={switchingBroker}
                        className={`relative text-left p-4 rounded-lg border-2 transition-all duration-300 cursor-pointer group ${
                            activeBroker === 'zerodha'
                                ? 'border-[#2196F3] bg-[#2196F3]/5 shadow-[0_0_15px_rgba(33,150,243,0.1)]'
                                : 'border-[#2A2E39] bg-[#1E222D] hover:border-[#2196F3]/40'
                        }`}
                    >
                        {activeBroker === 'zerodha' && (
                            <span className="absolute top-2 right-2 w-2 h-2 rounded-full bg-[#2196F3] animate-pulse" />
                        )}
                        <div className="flex items-center gap-2 mb-2">
                            <Shield className={`w-4 h-4 ${activeBroker === 'zerodha' ? 'text-[#2196F3]' : 'text-gray-500'}`} />
                            <span className={`text-sm font-semibold ${activeBroker === 'zerodha' ? 'text-[#2196F3]' : 'text-gray-300'}`}>Zerodha Kite</span>
                        </div>
                        <div className="text-[11px] text-gray-500 leading-relaxed">REST API · ₹20 per order</div>
                        <div className="mt-3 flex items-center gap-2">
                            <span className={`text-[9px] uppercase tracking-wider px-2 py-0.5 rounded font-mono font-bold ${
                                activeBroker === 'zerodha'
                                    ? 'bg-[#2196F3]/15 text-[#2196F3] border border-[#2196F3]/25'
                                    : 'bg-[#1E222D] text-gray-500 border border-[#2A2E39]'
                            }`}>
                                1-2s latency
                            </span>
                            {activeBroker === 'zerodha' && (
                                <span className="text-[9px] uppercase tracking-wider px-2 py-0.5 rounded font-mono font-bold bg-[#2196F3]/15 text-[#2196F3] border border-[#2196F3]/25">
                                    Active
                                </span>
                            )}
                        </div>
                    </button>
                </div>
            </div>
        </div>

        {/* ═══════ Angel One SmartAPI Credentials ═══════ */}
        <div className="bg-[#131722] rounded-lg border border-[#2A2E39] overflow-hidden shadow-xl shadow-black/20">
            <div className="p-4 border-b border-[#2A2E39] bg-[#1E222D] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <div className="flex items-center gap-3">
                    <Zap className="w-4 h-4 text-[#26a69a]" />
                    <h3 className="text-[#D1D4DC] font-semibold text-sm font-sans">Angel One SmartAPI Credentials</h3>
                </div>
                <span className={`text-[9px] uppercase tracking-wider px-2 py-0.5 rounded font-mono font-bold ${
                    activeBroker === 'angel'
                        ? 'bg-[#26a69a]/15 text-[#26a69a] border border-[#26a69a]/25'
                        : 'bg-[#1E222D] text-gray-500 border border-[#2A2E39]'
                }`}>
                    {activeBroker === 'angel' ? 'Active Broker' : 'Inactive'}
                </span>
            </div>
            <div className="p-5">
                <p className="text-xs text-gray-400 mb-4 leading-relaxed">
                    Enter your Angel One SmartAPI credentials for free WebSocket data feeds and zero-latency order execution.
                </p>

                <div className="flex flex-col gap-4">
                    {/* Client Code */}
                    <div>
                        <label className="text-[10px] text-gray-500 font-bold uppercase tracking-wider mb-1.5 block flex items-center gap-2">
                            <KeyRound className="w-3 h-3 text-[#26a69a]" /> Client Code
                        </label>
                        <input
                            type="text"
                            value={angelClientCode}
                            onChange={(e) => setAngelClientCode(e.target.value)}
                            className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-4 py-2 text-white font-mono text-xs focus:outline-none focus:border-[#26a69a] transition-colors"
                            placeholder="Enter Angel One Client Code"
                        />
                    </div>

                    {/* Password */}
                    <div>
                        <label className="text-[10px] text-gray-500 font-bold uppercase tracking-wider mb-1.5 block flex items-center gap-2">
                            <Shield className="w-3 h-3 text-[#ef5350]" /> Password
                        </label>
                        <div className="relative">
                            <input
                                type={showAngelPassword ? 'text' : 'password'}
                                value={angelPassword}
                                onChange={(e) => setAngelPassword(e.target.value)}
                                className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-4 py-2 pr-10 text-white font-mono text-xs focus:outline-none focus:border-[#26a69a] transition-colors"
                                placeholder="••••••••••••••••"
                            />
                            <button
                                type="button"
                                onClick={() => setShowAngelPassword(!showAngelPassword)}
                                className="absolute right-3 top-2 text-gray-500 hover:text-gray-300 transition-colors focus:outline-none h-8 flex items-center"
                            >
                                {showAngelPassword ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                            </button>
                        </div>
                    </div>

                    {/* API Key */}
                    <div>
                        <label className="text-[10px] text-gray-500 font-bold uppercase tracking-wider mb-1.5 block flex items-center gap-2">
                            <KeyRound className="w-3 h-3 text-[#2196F3]" /> API Key
                        </label>
                        <input
                            type="text"
                            value={angelApiKey}
                            onChange={(e) => setAngelApiKey(e.target.value)}
                            className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-4 py-2 text-white font-mono text-xs focus:outline-none focus:border-[#26a69a] transition-colors"
                            placeholder="Enter SmartAPI Key"
                        />
                    </div>

                    {/* TOTP Key */}
                    <div>
                        <label className="text-[10px] text-gray-500 font-bold uppercase tracking-wider mb-1.5 block flex items-center gap-2">
                            <Shield className="w-3 h-3 text-[#F59E0B]" /> TOTP Key
                        </label>
                        <div className="relative">
                            <input
                                type={showAngelTotp ? 'text' : 'password'}
                                value={angelTotpKey}
                                onChange={(e) => setAngelTotpKey(e.target.value)}
                                className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-4 py-2 pr-10 text-white font-mono text-xs focus:outline-none focus:border-[#26a69a] transition-colors"
                                placeholder="••••••••••••••••"
                            />
                            <button
                                type="button"
                                onClick={() => setShowAngelTotp(!showAngelTotp)}
                                className="absolute right-3 top-2 text-gray-500 hover:text-gray-300 transition-colors focus:outline-none h-8 flex items-center"
                            >
                                {showAngelTotp ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                            </button>
                        </div>
                    </div>

                    {/* Angel Status Message */}
                    {angelStatus && (
                        <div className={`p-3 rounded-lg text-xs font-mono ${
                            angelStatus.toLowerCase().includes('fail') || angelStatus.toLowerCase().includes('offline')
                                ? 'bg-[#ef5350]/10 border border-[#ef5350]/20 text-[#ef5350]'
                                : 'bg-[#26a69a]/10 border border-[#26a69a]/20 text-[#26a69a]'
                        }`}>
                            {angelStatus}
                        </div>
                    )}

                    {/* Action Buttons */}
                    <div className="flex items-center gap-3 mt-2 pt-4 border-t border-[#2A2E39]/40">
                        <button
                            type="button"
                            onClick={handleAngelSave}
                            disabled={angelSaving || !angelClientCode || !angelPassword || !angelApiKey || !angelTotpKey}
                            className={`flex items-center gap-2 px-5 py-2 rounded text-xs uppercase font-bold transition-all ${
                                angelSaving || !angelClientCode || !angelPassword || !angelApiKey || !angelTotpKey
                                    ? 'bg-gray-800 text-gray-500 cursor-not-allowed border border-[#2A2E39]'
                                    : 'bg-[#26a69a]/10 hover:bg-[#26a69a]/20 border border-[#26a69a]/30 text-[#26a69a] active:scale-[0.98] cursor-pointer'
                            }`}
                        >
                            {angelSaving ? (
                                <span className="animate-pulse">Saving...</span>
                            ) : (
                                <><Link className="w-3.5 h-3.5" /> Save & Connect</>
                            )}
                        </button>
                        <button
                            type="button"
                            onClick={handleAngelTest}
                            disabled={angelTesting}
                            className={`flex items-center gap-2 px-4 py-2 rounded text-xs uppercase font-bold transition-all ${
                                angelTesting
                                    ? 'bg-gray-800 text-gray-500 cursor-not-allowed border border-[#2A2E39]'
                                    : 'bg-white/5 hover:bg-white/10 border border-[#2A2E39] text-gray-300 hover:text-white active:scale-[0.98] cursor-pointer'
                            }`}
                        >
                            {angelTesting ? (
                                <span className="animate-pulse">Testing...</span>
                            ) : (
                                <><CheckCircle2 className="w-3.5 h-3.5" /> Test Connection</>
                            )}
                        </button>
                    </div>
                </div>
            </div>
        </div>

        {/* Kite Connect API Integration */}
        <div className="bg-[#131722] rounded-lg border border-[#2A2E39] overflow-hidden shadow-xl shadow-black/20">
            <div className="p-4 border-b border-[#2A2E39] bg-[#1E222D] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <div className="flex items-center gap-3">
                    <div className="relative flex items-center">
                        <span className="w-2 h-2 rounded-full absolute -right-0.5 -top-0.5 bg-red-500 animate-pulse"></span>
                        <img src="https://zerodha.com/static/images/logo.svg" alt="Zerodha logo" className="h-4 filter brightness-0 invert opacity-90" />
                    </div>
                    <h3 className="text-[#D1D4DC] font-semibold text-sm border-l border-gray-600 pl-3 font-sans">Kite Connect REST API v3</h3>
                </div>
                <div>
                   {status === 'connected' ? (
                       <span className="text-[9px] uppercase tracking-wider px-2 py-0.5 rounded font-mono font-bold bg-[#26a69a]/15 text-[#26a69a] border border-[#26a69a]/25">
                           Live Broker Active
                       </span>
                   ) : (
                       <span className="text-[9px] uppercase tracking-wider px-2 py-0.5 rounded font-mono font-bold bg-[#F59E0B]/15 text-[#F59E0B] border border-[#F59E0B]/25">
                           Simulation Dev Base
                       </span>
                   )}
                </div>
            </div>
            
            <div className="p-5">
                <p className="text-xs text-gray-400 mb-4 leading-relaxed">
                    Synchronize real-time intraday trade portfolios, trigger margins, and push orders through Zerodha's professional production API.
                </p>

                <form onSubmit={handleConnect} className="flex flex-col gap-4">
                    <div>
                        <label className="text-[10px] text-gray-500 font-bold uppercase tracking-wider mb-1.5 block flex items-center gap-2">
                            <KeyRound className="w-3 h-3 text-[#2196F3]" /> Kite API Key Auth Token
                        </label>
                        <div className="relative">
                            <input 
                                type={showApiKey ? "text" : "password"} 
                                name="apiKey" 
                                value={apiKey}
                                onChange={(e) => setApiKey(e.target.value)}
                                className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-4 py-2 pr-10 text-white font-mono text-xs focus:outline-none focus:border-[#2196F3] transition-colors"
                                placeholder="Enter your Kite Connect API Key"
                                disabled={status === 'connected'}
                            />
                            <button
                                type="button"
                                onClick={() => setShowApiKey(!showApiKey)}
                                className="absolute right-3 top-2 text-gray-500 hover:text-gray-300 transition-colors focus:outline-none h-8 flex items-center"
                            >
                                {showApiKey ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                            </button>
                        </div>
                    </div>

                    <div>
                        <label className="text-[10px] text-gray-500 font-bold uppercase tracking-wider mb-1.5 block flex items-center gap-2">
                            <Shield className="w-3 h-3 text-[#ef5350]" /> API Signature Secret Hash
                        </label>
                        <div className="relative">
                            <input 
                                type={showApiSecret ? "text" : "password"} 
                                name="apiSecret" 
                                value={apiSecret}
                                onChange={(e) => setApiSecret(e.target.value)}
                                className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-4 py-2 pr-10 text-white font-mono text-xs focus:outline-none focus:border-[#2196F3] transition-colors"
                                placeholder="••••••••••••••••••••••••••••"
                                disabled={status === 'connected'}
                            />
                            <button
                                type="button"
                                onClick={() => setShowApiSecret(!showApiSecret)}
                                className="absolute right-3 top-2 text-gray-500 hover:text-gray-300 transition-colors focus:outline-none h-8 flex items-center"
                            >
                                {showApiSecret ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                            </button>
                        </div>
                    </div>

                    {status === 'connecting' && (
                        <div className="mt-2 p-4 bg-[#2196F3]/10 border border-[#2196F3]/30 rounded-lg animate-in fade-in slide-in-from-top-2">
                            <label className="text-[10px] text-[#2196F3] font-bold uppercase tracking-wider mb-2 block">
                                Step 2: Paste Request Token
                            </label>
                            <p className="text-xs text-gray-400 mb-3 leading-relaxed">
                                Copy the <strong>request_token</strong> from the URL of the page that says "This site can't be reached" and paste it here.
                            </p>
                            <div className="flex gap-2">
                                <input 
                                    type="text" 
                                    value={requestToken}
                                    onChange={(e) => setRequestToken(e.target.value)}
                                    className="flex-1 bg-[#1E222D] border border-[#2196F3]/50 rounded px-4 py-2 text-white font-mono text-xs focus:outline-none focus:border-[#2196F3] transition-colors"
                                    placeholder="Paste request_token here..."
                                />
                                <button
                                    type="button"
                                    onClick={handleCompleteLogin}
                                    disabled={!requestToken}
                                    className="px-4 py-2 bg-[#2196F3] text-white text-xs font-bold uppercase rounded hover:bg-[#1E88E5] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                                >
                                    Verify
                                </button>
                            </div>
                        </div>
                    )}
                    
                    <div className="flex items-center justify-between mt-2 pt-4 border-t border-[#2A2E39]/40 gap-4 flex-wrap">
                        {status === 'connected' ? (
                            <div className="flex items-center gap-1.5 text-[#26a69a] bg-[#26a69a]/10 border border-[#26a69a]/20 px-3 py-1 rounded text-[11px] uppercase font-bold tracking-wider">
                                <CheckCircle2 className="w-3.5 h-3.5" /> Connected to Kite Core
                            </div>
                        ) : (
                            <div className="text-[10px] text-gray-500 font-mono">Simulated workspace active. No connection fees.</div>
                        )}
                        
                        <div className="flex gap-2">
                            {status === 'connected' && (
                                <button
                                   type="button"
                                   onClick={() => {
                                       setStatus('disconnected');
                                       setIsKiteConnected(false);
                                       notify?.("Disconnected Zerodha Kite integration. Returned to Simulator mode.", "info");
                                   }}
                                   className="px-4 py-1.5 rounded text-[10px] border border-red-500/20 text-[#ef5355] bg-red-500/5 hover:bg-red-500/10 font-bold uppercase transition-all cursor-pointer"
                                >
                                     Disconnect
                                </button>
                            )}
                            <button 
                                type="submit" 
                                disabled={status === 'connected' || status === 'connecting' || !apiKey || !apiSecret}
                                className={`flex items-center gap-2 px-5 py-2 rounded text-xs uppercase font-bold transition-all ${
                                    status === 'connected' || status === 'connecting'
                                    ? 'bg-gray-800 text-gray-500 cursor-not-allowed border border-[#2A2E39]'
                                    : 'bg-[#2196F3]/10 hover:bg-[#2196F3]/20 border border-[#2196F3]/30 text-[#2196F3] active:scale-[0.98] cursor-pointer'
                                }`}
                            >
                                {status === 'connecting' ? (
                                    <span className="animate-pulse">Awaiting Token...</span>
                                ) : status === 'connected' ? (
                                    'Link Online'
                                ) : (
                                    <>
                                        <Link className="w-3.5 h-3.5" /> Connect Broker
                                    </>
                                )}
                            </button>
                        </div>
                    </div>
                </form>
            </div>
        </div>

        {/* Trade Simulator Ledger Control */}
        {cash !== undefined && setCash && (
            <div className="bg-[#131722] rounded-lg border border-[#2A2E39] overflow-hidden shadow-xl shadow-black/20">
                <div className="p-4 border-b border-[#2A2E39] bg-[#1E222D] flex items-center justify-between">
                    <div className="flex items-center gap-2">
                        <Wallet className="w-4 h-4 text-[#2196F3]" />
                        <h3 className="text-[#D1D4DC] uppercase tracking-wider text-[11px] font-bold">Simulation Sandbox Ledger</h3>
                    </div>
                    <span className="text-[9px] uppercase tracking-wider px-2 py-0.5 rounded font-mono font-bold bg-[#2196F3]/15 text-[#2196F3] border border-[#2196F3]/25">
                        High Fidelity Simulator
                    </span>
                </div>
                <div className="p-5 flex flex-col gap-4">
                    <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 bg-[#1D212E] p-4 rounded-lg border border-[#2A2E39]/40">
                        <div>
                            <span className="text-[10px] text-gray-500 font-bold uppercase tracking-wider block">Available Trade Balance</span>
                            <span className="text-xl md:text-2xl font-bold font-mono tracking-tight text-white block mt-1">
                                ₹{cash.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                            </span>
                        </div>
                        <div className="flex gap-2 w-full sm:w-auto">
                            <button
                                type="button"
                                onClick={() => {
                                    setCash(prev => prev + 500000);
                                    notify?.("Added ₹5,00,000 virtual balance to your workspace ledger!", "success");
                                }}
                                className="flex-1 sm:flex-initial px-3 py-1.5 rounded text-[10px] bg-white/5 border border-[#2A2E39] text-gray-300 hover:bg-white/10 hover:text-white font-bold uppercase transition-all cursor-pointer"
                            >
                                +₹5L Cash
                            </button>
                            <button
                                type="button"
                                onClick={() => {
                                    setCash(prev => prev + 1000000);
                                    notify?.("Added ₹10,00,000 virtual balance to your workspace ledger!", "success");
                                }}
                                className="flex-1 sm:flex-initial px-3 py-1.5 rounded text-[10px] bg-white/5 border border-[#2A2E39] text-gray-300 hover:bg-white/10 hover:text-white font-bold uppercase transition-all cursor-pointer"
                            >
                                +₹10L Cash
                            </button>
                        </div>
                    </div>

                    <div className="flex flex-col sm:flex-row items-center justify-between gap-4 pt-2">
                        <div className="flex items-start gap-2 max-w-sm">
                            <Info className="w-4 h-4 text-gray-500 shrink-0 mt-0.5" />
                            <p className="text-[11px] text-gray-500 leading-relaxed">
                                Complete ledger reset clears your portfolio positions, virtual ledger balance accounts, and active alerts back to genesis defaults.
                            </p>
                        </div>
                        <button
                            type="button"
                            onClick={() => {
                                const confirmReset = window.confirm("Are you sure you want to reset all positions and trade cash back to default ₹14.5 Lakhs?");
                                if (confirmReset) {
                                    setCash(1450000);
                                    setPositions?.([
                                        { symbol: 'RELIANCE', qty: 150, avgPrice: 2920.40 },
                                        { symbol: 'TCS', qty: 80, avgPrice: 3890.50 },
                                        { symbol: 'INFY', qty: 250, avgPrice: 1675.00 }
                                    ]);
                                    setTrades?.([]);
                                    notify?.("Ledger reset completed successfully!", "success");
                                }
                            }}
                            className="w-full sm:w-auto flex items-center justify-center gap-1.5 px-4 py-2 rounded text-[10px] border border-red-500/20 text-[#ef5355] bg-red-500/5 hover:bg-red-500/10 font-bold uppercase transition-all whitespace-nowrap cursor-pointer"
                        >
                            <RotateCcw className="w-3.5 h-3.5" /> Reset Ledger Defaults
                        </button>
                    </div>
                </div>
            </div>
        )}

        {/* Trading Preferences */}
        <div className="bg-[#131722] rounded-lg border border-[#2A2E39] overflow-hidden shadow-xl shadow-black/20">
            <div className="p-4 border-b border-[#2A2E39] bg-[#1E222D] flex items-center gap-2">
                <Sliders className="w-4 h-4 text-[#F59E0B]" />
                <h3 className="text-[#D1D4DC] uppercase tracking-wider text-[11px] font-bold">Trading Workspace Preferences</h3>
            </div>
            <div className="p-5 flex flex-col gap-0">
                 <div className="flex items-center justify-between py-3 border-b border-[#2D313F]/30">
                    <div>
                        <div className="text-gray-200 text-sm font-semibold">One-Click Intraday Trading</div>
                        <div className="text-[11px] text-gray-500 mt-0.5">Execute portfolio transactions immediately from the quick hub without verification overlays.</div>
                    </div>
                    <ToggleSwitch 
                      active={isOneClick} 
                      onClick={() => setIsOneClick(!isOneClick)} 
                    />
                </div>
                <div className="flex items-center justify-between py-3 border-b border-[#2D313F]/30">
                    <div>
                        <div className="text-gray-200 text-sm font-semibold">Automatic Risk/Reward Target Guidance</div>
                        <div className="text-[11px] text-gray-500 mt-0.5">Suggest optimal 1:2.5 risk reward bounds on all technical buy/sell orders.</div>
                    </div>
                    <ToggleSwitch 
                      active={isAutoRisk} 
                      onClick={() => setIsAutoRisk(!isAutoRisk)} 
                    />
                </div>
                <div className="flex items-center justify-between py-3">
                    <div>
                        <div className="text-gray-200 text-sm font-semibold">Live Terminal price ticks</div>
                        <div className="text-[11px] text-gray-500 mt-0.5">Activate background market loop to stream live ticker price fluctuations.</div>
                    </div>
                    <ToggleSwitch 
                      active={isStreaming} 
                      onClick={() => setIsStreaming(!isStreaming)} 
                    />
                </div>
            </div>
        </div>

        {/* Audio & Alerts Notifications Settings */}
        <div className="bg-[#131722] rounded-lg border border-[#2A2E39] overflow-hidden shadow-xl shadow-black/20">
            <div className="p-4 border-b border-[#2A2E39] bg-[#1E222D] flex items-center gap-2">
                <Bell className="w-4 h-4 text-[#26a69a]" />
                <h3 className="text-[#D1D4DC] uppercase tracking-wider text-[11px] font-bold">Audio & System Notifications</h3>
            </div>
            <div className="p-5 flex flex-col gap-0">
                 <div className="flex items-center justify-between py-4 border-b border-[#2D313F]/30">
                    <div className="flex items-center gap-3">
                         <div className={`p-2 rounded-lg bg-[#1E222D] border border-[#2A2E39] ${isSoundEnabled ? 'text-[#26a69a]' : 'text-gray-500'}`}>
                              {isSoundEnabled ? <Volume2 className="w-4.5 h-4.5" /> : <VolumeX className="w-4.5 h-4.5" />}
                         </div>
                         <div>
                             <div className="text-gray-200 text-sm font-semibold">Acoustic Web Synthesizer Soundscapes</div>
                             <div className="text-[11px] text-gray-500 mt-0.5">Play elegant sound chimes upon trade execution and radar alert triggers.</div>
                         </div>
                    </div>
                    <ToggleSwitch 
                      active={isSoundEnabled} 
                      onClick={() => setIsSoundEnabled(!isSoundEnabled)} 
                    />
                </div>
                <div className="flex items-center justify-between py-4">
                    <div>
                        <div className="text-gray-200 text-sm font-semibold">Aesthetic Toast Popups</div>
                        <div className="text-[11px] text-gray-500 mt-0.5">Push custom alerts to the upper-right dashboard when limits are crossed.</div>
                    </div>
                    <ToggleSwitch 
                      active={isOrderPush} 
                      onClick={() => setIsOrderPush(!isOrderPush)} 
                    />
                </div>
            </div>
        </div>
    </div>
  );
};
