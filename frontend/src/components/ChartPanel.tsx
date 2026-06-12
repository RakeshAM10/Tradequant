import React, { useEffect, useRef, useState } from 'react';
import { createChart, ColorType, CrosshairMode, CandlestickSeries, HistogramSeries, LineSeries } from 'lightweight-charts';
import { Candle, TechnicalIndicators } from '../types';
import { Minus, Type, Square, Trash2, Maximize2, Minimize2, ChevronDown } from 'lucide-react';

// All available candle intervals for fullscreen mode
const ALL_INTERVALS = [
  { value: '1min', label: '1m' },
  { value: '3min', label: '3m' },
  { value: '5min', label: '5m' },
  { value: '10min', label: '10m' },
  { value: '15min', label: '15m' },
  { value: '30min', label: '30m' },
  { value: '1hr', label: '1H' },
  { value: '2hr', label: '2H' },
  { value: '4hr', label: '4H' },
  { value: '1day', label: '1D' },
  { value: '1week', label: '1W' },
];

// View-range presets for outside (non-fullscreen) mode
const VIEW_RANGES = [
  { value: '1W', label: '1W', periods: 5 },
  { value: '1M', label: '1M', periods: 21 },
  { value: '3M', label: '3M', periods: 63 },
  { value: '6M', label: '6M', periods: 126 },
  { value: '1Y', label: '1Y', periods: 252 },
];

interface ChartPanelProps {
  symbol: string;
  data: Candle[];
  indicators: TechnicalIndicators;
  timeframe: string;
  setTimeframe: (tf: string) => void;
  candleInterval: string;
  setCandleInterval: (interval: string) => void;
}

export const ChartPanel: React.FC<ChartPanelProps> = ({ symbol, data, indicators, timeframe, setTimeframe, candleInterval, setCandleInterval }) => {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const rsiContainerRef = useRef<HTMLDivElement>(null);
  const macdContainerRef = useRef<HTMLDivElement>(null);

  const [activeIndicators, setActiveIndicators] = useState({
      MA20: false,
      MA50: false,
      MA200: false,
      BB: false,
      Vol: false
  });

  const [selectedDrawingTool, setSelectedDrawingTool] = useState<'cursor' | 'horizontal' | 'trend' | 'text' | 'rect'>('cursor');
  const selectedDrawingToolRef = useRef(selectedDrawingTool);
  const [isFullScreen, setIsFullScreen] = useState(false);
  const [showRSI, setShowRSI] = useState(false);
  const [showMACD, setShowMACD] = useState(false);

  // Fullscreen toggle: set default interval
  useEffect(() => {
    if (isFullScreen) {
      document.body.style.overflow = 'hidden';
      // Default to 5min when entering fullscreen
      setCandleInterval('5min');
    } else {
      document.body.style.overflow = '';
      // Reset to 1day candles when exiting fullscreen
      setCandleInterval('1day');
    }
    return () => {
      document.body.style.overflow = '';
    };
  }, [isFullScreen, setCandleInterval]);

  useEffect(() => {
    selectedDrawingToolRef.current = selectedDrawingTool;
  }, [selectedDrawingTool]);

  const seriesRefs = useRef<any>({});
  const customDrawingsRef = useRef<any[]>([]);
  const customMarkersRef = useRef<any[]>([]);

  // Determine visible range based on mode
  const isIntradayInterval = !['1day', '1week'].includes(candleInterval);
  const viewRangeConfig = VIEW_RANGES.find(v => v.value === timeframe);
  const periods = (isFullScreen || isIntradayInterval) ? 100 : (viewRangeConfig?.periods || 126);

  useEffect(() => {
    if (!chartContainerRef.current || data.length === 0) return;

    customDrawingsRef.current = [];
    customMarkersRef.current = [];

    const chartData = data.map(d => ({
      time: d.date as any,
      open: d.open,
      high: d.high,
      low: d.low,
      close: d.close,
      value: d.volume,
    }));

    const ma20Data = indicators.ma20.map((v, i) => ({ time: chartData[i]?.time, value: v })).filter(v => v.time && v.value !== null && v.value !== undefined) as any;
    const ma50Data = indicators.ma50.map((v, i) => ({ time: chartData[i]?.time, value: v })).filter(v => v.time && v.value !== null && v.value !== undefined) as any;
    const ma200Data = indicators.ma200.map((v, i) => ({ time: chartData[i]?.time, value: v })).filter(v => v.time && v.value !== null && v.value !== undefined) as any;
    
    const bbUpperData = indicators.bollinger.upper.map((v, i) => ({ time: chartData[i]?.time, value: v })).filter(v => v.time && v.value !== null && v.value !== undefined) as any;
    const bbLowerData = indicators.bollinger.lower.map((v, i) => ({ time: chartData[i]?.time, value: v })).filter(v => v.time && v.value !== null && v.value !== undefined) as any;

    const rsiData = indicators.rsi.map((v, i) => ({ time: chartData[i]?.time, value: v })).filter(v => v.time && v.value !== null && v.value !== undefined) as any;
    const macdLineData = indicators.macd.macdLine.map((v, i) => ({ time: chartData[i]?.time, value: v })).filter(v => v.time && v.value !== null && v.value !== undefined) as any;
    const signalLineData = indicators.macd.signalLine.map((v, i) => ({ time: chartData[i]?.time, value: v })).filter(v => v.time && v.value !== null && v.value !== undefined) as any;
    const macdHistData = indicators.macd.histogram.map((v, i) => ({ 
      time: chartData[i]?.time, 
      value: v, 
      color: (v ?? 0) >= 0 ? 'rgba(38, 166, 154, 0.8)' : 'rgba(239, 83, 80, 0.8)'
    })).filter(v => v.time && v.value !== null && v.value !== undefined) as any;

    // --- MAIN CHART ---
    const chart = createChart(chartContainerRef.current, {
      layout: { background: { type: ColorType.Solid, color: '#131722' }, textColor: '#d1d4dc' },
      grid: { vertLines: { color: '#2A2E39' }, horzLines: { color: '#2A2E39' } },
      width: chartContainerRef.current.clientWidth,
      height: chartContainerRef.current.clientHeight,
      crosshair: { mode: CrosshairMode.Normal, vertLine: { labelBackgroundColor: '#2B3139' }, horzLine: { labelBackgroundColor: '#2B3139' } },
      timeScale: { borderColor: '#2A2E39' },
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: '#26a69a', downColor: '#ef5350', borderVisible: false,
      wickUpColor: '#26a69a', wickDownColor: '#ef5350'
    });
    candleSeries.setData(chartData);

    const volumeSeries = chart.addSeries(HistogramSeries, {
      color: '#26a69a',
      priceFormat: { type: 'volume' },
      priceScaleId: '', // set as an overlay
      visible: activeIndicators.Vol
    });
    chart.priceScale('').applyOptions({
      scaleMargins: { top: 0.8, bottom: 0 },
    });
    volumeSeries.setData(chartData.map(d => ({
      time: d.time,
      value: d.value,
      color: d.close >= d.open ? 'rgba(38, 166, 154, 0.3)' : 'rgba(239, 83, 80, 0.3)'
    })));

    // Moving Averages
    const ma20Series = chart.addSeries(LineSeries, { color: '#2196F3', lineWidth: 2, title: 'MA20', visible: activeIndicators.MA20 });
    ma20Series.setData(ma20Data);
    const ma50Series = chart.addSeries(LineSeries, { color: '#FF9800', lineWidth: 2, title: 'MA50', visible: activeIndicators.MA50 });
    ma50Series.setData(ma50Data);
    const ma200Series = chart.addSeries(LineSeries, { color: '#F44336', lineWidth: 2, title: 'MA200', visible: activeIndicators.MA200 });
    ma200Series.setData(ma200Data);

    // Bollinger Bands
    const bbUpperSeries = chart.addSeries(LineSeries, { color: 'rgba(33, 150, 243, 0.3)', lineWidth: 1, lineStyle: 2, visible: activeIndicators.BB });
    bbUpperSeries.setData(bbUpperData);
    const bbLowerSeries = chart.addSeries(LineSeries, { color: 'rgba(33, 150, 243, 0.3)', lineWidth: 1, lineStyle: 2, visible: activeIndicators.BB });
    bbLowerSeries.setData(bbLowerData);

    seriesRefs.current = {
        candles: candleSeries,
        Vol: volumeSeries,
        MA20: ma20Series,
        MA50: ma50Series,
        MA200: ma200Series,
        BB_Upper: bbUpperSeries,
        BB_Lower: bbLowerSeries
    };

    // --- RSI CHART ---
    let rsiChart: any = null;
    if (showRSI && rsiContainerRef.current) {
        rsiChart = createChart(rsiContainerRef.current, {
          layout: { background: { type: ColorType.Solid, color: '#131722' }, textColor: '#d1d4dc' },
          grid: { vertLines: { color: '#2A2E39' }, horzLines: { color: '#2A2E39' } },
          width: rsiContainerRef.current.clientWidth,
          height: rsiContainerRef.current.clientHeight || 100,
          timeScale: { visible: false },
        });
        const rsiSeries = rsiChart.addSeries(LineSeries, { color: '#9c27b0', lineWidth: 2 });
        rsiSeries.setData(rsiData);
        rsiSeries.createPriceLine({ price: 70, color: 'rgba(239, 83, 80, 0.5)', lineStyle: 2, axisLabelVisible: true, title: 'OB' });
        rsiSeries.createPriceLine({ price: 30, color: 'rgba(38, 166, 154, 0.5)', lineStyle: 2, axisLabelVisible: true, title: 'OS' });
        rsiChart.timeScale().fitContent();
    }

    // --- MACD CHART ---
    let macdChart: any = null;
    if (showMACD && macdContainerRef.current) {
        macdChart = createChart(macdContainerRef.current, {
          layout: { background: { type: ColorType.Solid, color: '#131722' }, textColor: '#d1d4dc' },
          grid: { vertLines: { color: '#2A2E39' }, horzLines: { color: '#2A2E39' } },
          width: macdContainerRef.current.clientWidth,
          height: macdContainerRef.current.clientHeight || 100,
          timeScale: { borderColor: '#2A2E39' },
        });
        macdChart.addSeries(HistogramSeries, {}).setData(macdHistData);
        macdChart.addSeries(LineSeries, { color: '#2196F3', lineWidth: 2 }).setData(macdLineData);
        macdChart.addSeries(LineSeries, { color: '#FF9800', lineWidth: 2 }).setData(signalLineData);
        macdChart.timeScale().fitContent();
    }

    // Set visible range to make candles look nice and large
    const defaultVisible = Math.min(chartData.length, periods);
    chart.timeScale().setVisibleLogicalRange({
      from: chartData.length - defaultVisible,
      to: chartData.length - 1,
    });

    // --- Dynamic Click Drawings ---
    chart.subscribeClick((param) => {
        if (!param.point || !param.time) return;
        const clickedPrice = candleSeries.coordinateToPrice(param.point.y);
        if (clickedPrice === null || clickedPrice === undefined) return;

        const tool = selectedDrawingToolRef.current;
        if (tool === 'horizontal') {
            const line = candleSeries.createPriceLine({
                price: clickedPrice,
                color: '#2196F3',
                lineWidth: 2,
                lineStyle: 0,
                title: `Line level: ₹${clickedPrice.toFixed(1)}`,
                axisLabelVisible: true
            });
            customDrawingsRef.current.push({ type: 'horizontal', handle: line, series: candleSeries });
            setSelectedDrawingTool('cursor');
        } else if (tool === 'rect') {
            const lineUpper = candleSeries.createPriceLine({
                price: clickedPrice * 1.008,
                color: '#26a69a',
                lineWidth: 1,
                lineStyle: 2,
                title: 'Resistance Range Top',
            });
            const lineLower = candleSeries.createPriceLine({
                price: clickedPrice * 0.992,
                color: '#ef5350',
                lineWidth: 1,
                lineStyle: 2,
                title: 'Support Range Bottom',
            });
            customDrawingsRef.current.push({ type: 'rect', handle: lineUpper, series: candleSeries });
            customDrawingsRef.current.push({ type: 'rect', handle: lineLower, series: candleSeries });
            setSelectedDrawingTool('cursor');
        } else if (tool === 'text') {
            const newMarker = {
                time: param.time,
                position: 'aboveBar' as const,
                color: '#FF9800',
                shape: 'arrowDown' as const,
                text: `Key Price Interest ₹${clickedPrice.toFixed(1)}`
            };
            customMarkersRef.current = [...customMarkersRef.current, newMarker];
            (candleSeries as any).setMarkers(customMarkersRef.current);
            setSelectedDrawingTool('cursor');
        } else if (tool === 'trend') {
             const trendLine = chart.addSeries(LineSeries, {
                color: '#FF9800',
                lineWidth: 2,
                lineStyle: 1,
                title: 'Symmetric Trend'
             });
             const timeStr = param.time as string;
             const candleIdx = chartData.findIndex(d => d.time === timeStr);
             const trendPoints = [];
             if (candleIdx !== -1) {
                 const step = Math.min(15, chartData.length - 1 - candleIdx);
                 for (let k = 0; k <= step; k++) {
                     const c = chartData[candleIdx + k];
                     trendPoints.push({ time: c.time, value: clickedPrice + (k * (c.close - clickedPrice) / 15) });
                 }
             }
             trendLine.setData(trendPoints);
             customDrawingsRef.current.push({ type: 'trend', handle: trendLine, series: chart });
             setSelectedDrawingTool('cursor');
        }
    });

    const handleResize = () => {
      if (chartContainerRef.current) chart.applyOptions({ width: chartContainerRef.current.clientWidth, height: chartContainerRef.current.clientHeight });
      if (showRSI && rsiContainerRef.current && rsiChart) rsiChart.applyOptions({ width: rsiContainerRef.current.clientWidth, height: rsiContainerRef.current.clientHeight || 100 });
      if (showMACD && macdContainerRef.current && macdChart) macdChart.applyOptions({ width: macdContainerRef.current.clientWidth, height: macdContainerRef.current.clientHeight || 100 });
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
      if (rsiChart) rsiChart.remove();
      if (macdChart) macdChart.remove();
    };
  }, [data, indicators, periods, isFullScreen, showRSI, showMACD]);

  // Handle visibility changes without destroying charts
  useEffect(() => {
      if (seriesRefs.current.MA20) seriesRefs.current.MA20.applyOptions({ visible: activeIndicators.MA20 });
      if (seriesRefs.current.MA50) seriesRefs.current.MA50.applyOptions({ visible: activeIndicators.MA50 });
      if (seriesRefs.current.MA200) seriesRefs.current.MA200.applyOptions({ visible: activeIndicators.MA200 });
      if (seriesRefs.current.BB_Upper) seriesRefs.current.BB_Upper.applyOptions({ visible: activeIndicators.BB });
      if (seriesRefs.current.BB_Lower) seriesRefs.current.BB_Lower.applyOptions({ visible: activeIndicators.BB });
      if (seriesRefs.current.Vol) seriesRefs.current.Vol.applyOptions({ visible: activeIndicators.Vol });
  }, [activeIndicators]);

  const toggleIndicator = (ind: keyof typeof activeIndicators) => {
      setActiveIndicators(prev => ({ ...prev, [ind]: !prev[ind] }));
  };

  const clearAllDrawings = () => {
       customDrawingsRef.current.forEach(item => {
           try {
               if (item.type === 'horizontal' || item.type === 'rect') {
                   item.series.removePriceLine(item.handle);
               } else if (item.type === 'trend') {
                   item.series.remove();
               }
           } catch(e) {
               console.error("Deregister drawing error:", e);
           }
       });
       customDrawingsRef.current = [];
       customMarkersRef.current = [];
       if (seriesRefs.current.candles) {
            seriesRefs.current.candles.setMarkers([]);
       }
  };

  const cleanSymbol = symbol.split('.')[0];
  const { marketCap, peRatio } = React.useMemo(() => {
    let seed = 0;
    for (let i = 0; i < cleanSymbol.length; i++) {
      seed += cleanSymbol.charCodeAt(i);
    }
    const cap = (seed % 10 * 0.8 + 2.5).toFixed(1);
    const pe = (seed % 18 + 19.5).toFixed(1);
    return { marketCap: cap, peRatio: pe };
  }, [cleanSymbol]);

  const high52 = data.length > 0 ? Math.max(...data.map(d => d.high)) : 0;
  const low52 = data.length > 0 ? Math.min(...data.map(d => d.low)) : 0;

  // Get current interval label for dropdown
  const currentIntervalLabel = ALL_INTERVALS.find(i => i.value === candleInterval)?.label || candleInterval;

  return (
    <div className={`flex flex-col gap-2 bg-[#0B0E11] transition-all duration-300 overflow-hidden ${
      isFullScreen 
        ? 'fixed inset-0 z-[100] w-screen h-screen p-4' 
        : 'w-full h-full p-2 rounded-xl'
    }`}>
      
      <div className="flex justify-between items-center bg-[#131722] p-1.5 rounded-lg border border-[#2A2E39] w-full min-w-0 overflow-visible gap-4 flex-wrap relative z-20">
          <div className="flex items-center text-xs font-semibold text-gray-400 flex-shrink-0 gap-1">
            {/* ─── Dropdown timeframe selector (available in both fullscreen and normal mode) ─── */}
            <div className="relative">
              <select
                value={candleInterval}
                onChange={(e) => setCandleInterval(e.target.value)}
                className="flex items-center gap-1.5 pl-3 pr-8 py-1.5 rounded-lg bg-[#1E222D] border border-[#2A2E39] hover:border-[#2196F3]/50 transition-all text-[#2196F3] font-bold text-xs min-w-[90px] appearance-none cursor-pointer outline-none"
              >
                <optgroup label="Intraday" className="bg-[#1E222D] text-gray-400">
                  {ALL_INTERVALS.filter(i => !['1day', '1week'].includes(i.value)).map(interval => (
                    <option key={interval.value} value={interval.value} className="bg-[#1E222D] text-white font-medium">
                      {interval.label}
                    </option>
                  ))}
                </optgroup>
                <optgroup label="Swing" className="bg-[#1E222D] text-gray-400">
                  {ALL_INTERVALS.filter(i => ['1day', '1week'].includes(i.value)).map(interval => (
                    <option key={interval.value} value={interval.value} className="bg-[#1E222D] text-white font-medium">
                      {interval.label}
                    </option>
                  ))}
                </optgroup>
              </select>
              <ChevronDown className="w-3.5 h-3.5 absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none text-gray-400" />
            </div>

            {!isFullScreen && !['1day', '1week'].includes(candleInterval) && (
              <span className="ml-2 text-[10px] uppercase font-bold text-gray-500 font-mono">
                Intraday Active
              </span>
            )}

            {!isFullScreen && ['1day', '1week'].includes(candleInterval) && (
              <>
                <div className="h-6 w-[1px] bg-[#2A2E39] mx-2 flex-shrink-0"></div>
                {/* ─── VIEW-RANGE PRESETS: Shown next to dropdown when swing candles selected ─── */}
                <div className="flex items-center gap-1">
                  {VIEW_RANGES.map(vr => (
                    <button
                      key={vr.value}
                      onClick={() => setTimeframe(vr.value)}
                      className={`px-3 py-1.5 rounded text-xs font-semibold transition-colors duration-200 flex-shrink-0 ${timeframe === vr.value ? 'bg-[#2196F3] text-white shadow' : 'hover:bg-[#2A2E39] text-[#787B86]'}`}
                    >
                      {vr.label}
                    </button>
                  ))}
                </div>
              </>
            )}
            
            <div className="h-6 w-[1px] bg-[#2A2E39] mx-2 flex-shrink-0"></div>
            
            {/* Interactive Drawings Toolbar */}
            <div className="flex items-center gap-1 bg-[#1E222D] p-1 rounded-md border border-[#2A2E39] flex-shrink-0">
                <button 
                  onClick={() => setSelectedDrawingTool('trend')}
                  className={`p-1 rounded transition-all flex-shrink-0 ${selectedDrawingTool === 'trend' ? 'bg-[#2196F3] text-white shadow-lg' : 'text-gray-400 hover:text-white hover:bg-[#2A2E39]'}`}
                  title="Trend Line Drawing (Click chart to cast)"
                >
                  <Minus className="w-3.5 h-3.5 rotate-45 stroke-[2]" />
                </button>
                <button 
                  onClick={() => setSelectedDrawingTool('horizontal')}
                  className={`p-1 rounded transition-all flex-shrink-0 ${selectedDrawingTool === 'horizontal' ? 'bg-[#2196F3] text-white shadow-lg' : 'text-gray-400 hover:text-white hover:bg-[#2A2E39]'}`}
                  title="Horizontal Price Level (Click chart to lock Support/Resistance)"
                >
                  <Minus className="w-3.5 h-3.5 stroke-[2]" />
                </button>
                <button 
                  onClick={() => setSelectedDrawingTool('rect')}
                  className={`p-1 rounded transition-all flex-shrink-0 ${selectedDrawingTool === 'rect' ? 'bg-[#2196F3] text-white shadow-lg' : 'text-gray-400 hover:text-white hover:bg-[#2A2E39]'}`}
                  title="Draw Support/Resistance target range zones"
                >
                  <Square className="w-3.5 h-3.5" />
                </button>
                <button 
                  onClick={() => setSelectedDrawingTool('text')}
                  className={`p-1 rounded transition-all flex-shrink-0 ${selectedDrawingTool === 'text' ? 'bg-[#2196F3] text-white shadow-lg' : 'text-gray-400 hover:text-white hover:bg-[#2A2E39]'}`}
                  title="Annotate (Click any candle to leave Note)"
                >
                  <Type className="w-3.5 h-3.5" />
                </button>
                {(customDrawingsRef.current.length > 0 || customMarkersRef.current.length > 0) && (
                    <button 
                      onClick={clearAllDrawings}
                      className="p-1 rounded text-[#ef5350] hover:bg-red-500/15 transition-all border border-red-500/10 hover:border-red-500/30 flex-shrink-0"
                      title="Clear drawings"
                    >
                      <Trash2 className="w-3.5 h-3.5 font-bold" />
                    </button>
                )}
            </div>
            {selectedDrawingTool !== 'cursor' && (
                <span className="ml-3 text-[10px] uppercase tracking-wider font-mono font-black text-[#FF9800] bg-[#FF9800]/10 px-2 py-1 rounded animate-pulse flex-shrink-0">
                     🎯 Tap chart to place {selectedDrawingTool}
                </span>
            )}
          </div>

          <div className="flex items-center gap-2 flex-shrink-0">
              {Object.keys(activeIndicators).map((key) => (
                  <button 
                      key={key}
                      onClick={() => toggleIndicator(key as keyof typeof activeIndicators)}
                      className={`px-2.5 py-1 text-[10px] font-bold rounded-full transition-colors flex-shrink-0 ${
                          activeIndicators[key as keyof typeof activeIndicators] 
                          ? 'bg-[#2196F3]/20 text-[#2196F3] border border-[#2196F3]/30' 
                          : 'bg-[#1E222D] text-gray-500 border border-[#2A2E39] hover:bg-[#2A2E39]'
                      }`}
                  >
                      {key}
                  </button>
              ))}

              <button 
                  onClick={() => setShowRSI(!showRSI)}
                  className={`px-2.5 py-1 text-[10px] font-bold rounded-full transition-colors flex-shrink-0 ${
                      showRSI 
                      ? 'bg-purple-500/20 text-purple-400 border border-purple-500/30 font-bold' 
                      : 'bg-[#1E222D] text-gray-500 border border-[#2A2E39] hover:bg-[#2A2E39]'
                  }`}
              >
                  RSI (14)
              </button>

              <button 
                  onClick={() => setShowMACD(!showMACD)}
                  className={`px-2.5 py-1 text-[10px] font-bold rounded-full transition-colors flex-shrink-0 ${
                      showMACD 
                      ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30 font-bold' 
                      : 'bg-[#1E222D] text-gray-500 border border-[#2A2E39] hover:bg-[#2A2E39]'
                  }`}
              >
                  MACD
              </button>
              
              <div className="h-6 w-[1px] bg-[#2A2E39] mx-1 flex-shrink-0"></div>
              <button
                 onClick={() => setIsFullScreen(!isFullScreen)}
                 className={`p-1.5 rounded-lg transition-colors border flex-shrink-0 ${
                   isFullScreen 
                     ? 'bg-red-500/20 text-red-500 border-red-500/30 hover:bg-red-500/30' 
                     : 'bg-[#1E222D] text-gray-400 border border-[#2A2E39] hover:text-white hover:bg-[#2A2E39]'
                 }`}
                 title={isFullScreen ? "Exit Full Screen" : "Maximize / View Full Screen"}
              >
                 {isFullScreen ? (
                   <Minimize2 className="w-3.5 h-3.5" />
                 ) : (
                   <Maximize2 className="w-3.5 h-3.5" />
                 )}
              </button>
          </div>
      </div>

      <div className="flex-1 bg-[#131722] rounded-lg border border-[#2A2E39] overflow-hidden min-h-[300px] relative">
         {/* Loading overlay when switching timeframes */}
         {data.length === 0 && (
           <div className="absolute inset-0 flex items-center justify-center bg-[#131722] z-10">
             <div className="flex flex-col items-center gap-3">
               <div className="w-8 h-8 border-2 border-[#2196F3] border-t-transparent rounded-full animate-spin"></div>
               <span className="text-xs text-gray-400 font-mono">Loading {currentIntervalLabel} candles...</span>
             </div>
           </div>
         )}
         <div ref={chartContainerRef} className="absolute inset-0" />
      </div>

      <div className="flex flex-wrap items-center gap-3 px-3 py-2 text-[11px] font-mono text-gray-400 bg-[#131722] rounded-lg border border-[#2A2E39] shadow-inner">
          <span className="font-bold text-[#2196F3] text-xs font-sans tracking-wide px-2 py-0.5 bg-[#2196F3]/10 rounded">{cleanSymbol}</span>
          <div className="w-[1px] h-3 bg-[#2A2E39]"></div>
          <span>Exchange: <span className="text-[#D1D4DC]">NSE</span></span>
          <div className="w-[1px] h-3 bg-[#2A2E39]"></div>
          <span>Interval: <span className="text-[#2196F3] font-bold">{currentIntervalLabel}</span></span>
          <div className="w-[1px] h-3 bg-[#2A2E39]"></div>
          <span>Market Cap: <span className="text-gray-300">₹{marketCap}L Cr</span></span>
          <div className="w-[1px] h-3 bg-[#2A2E39]"></div>
          <span>P/E: <span className="text-gray-300">{peRatio}</span></span>
          <div className="w-[1px] h-3 bg-[#2A2E39]"></div>
          <span>52W High: <span className="text-green-400">₹{high52.toLocaleString('en-IN', {maximumFractionDigits:0})}</span></span>
          <div className="w-[1px] h-3 bg-[#2A2E39]"></div>
          <span>52W Low: <span className="text-red-400">₹{low52.toLocaleString('en-IN', {maximumFractionDigits:0})}</span></span>
      </div>

      {showRSI && (
        <div className="bg-[#131722] rounded-lg border border-[#2A2E39] p-2 relative h-[130px] flex flex-col justify-end">
          <div className="text-[10px] text-gray-400 font-mono absolute top-2 left-2 z-10 bg-[#131722]/90 px-1.5 py-0.5 rounded border border-[#2A2E39]">RSI (14)</div>
          <div ref={rsiContainerRef} className="w-full h-[100px]" />
        </div>
      )}

      {showMACD && (
        <div className="bg-[#131722] rounded-lg border border-[#2A2E39] p-2 relative h-[130px] flex flex-col justify-end">
          <div className="text-[10px] text-gray-400 font-mono absolute top-2 left-2 z-10 bg-[#131722]/90 px-1.5 py-0.5 rounded border border-[#2A2E39]">MACD (12, 26, 9)</div>
          <div ref={macdContainerRef} className="w-full h-[100px]" />
        </div>
      )}
    </div>
  );
};
