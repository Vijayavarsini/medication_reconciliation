export default function RiskFactorsPanel({
  factors,
  title = 'Risk Factors',
  showOtherFactorsTitle = true,
}) {
  if (!factors || factors.length === 0) return null;

  const uniqueFactors = factors.reduce((acc, factor) => {
    const key = typeof factor === 'string' ? factor.trim().toLowerCase() : String(factor);
    if (acc.seen.has(key)) {
      return acc;
    }
    acc.seen.add(key);
    acc.items.push(factor);
    return acc;
  }, { items: [], seen: new Set() }).items;

  // Parse and categorize factors
  const parsed = uniqueFactors.map(factor => {
    const highRiskMatch = factor.match(/^High-risk:\s*(.+?)\s*\((boxed warning|safety warnings)\)$/);
    if (highRiskMatch) {
      return {
        type: 'medication',
        drug: highRiskMatch[1],
        reason: highRiskMatch[2],
        original: factor
      };
    }
    return { type: 'other', text: factor, original: factor };
  });

  // Group factors
  const boxedWarnings = parsed.filter(f => f.type === 'medication' && f.reason === 'boxed warning');
  const safetyWarnings = parsed.filter(f => f.type === 'medication' && f.reason === 'safety warnings');
  const otherFactors = parsed.filter(f => f.type === 'other');

  const renderChip = (item, colorClass) => {
    if (item.type === 'medication') {
      return (
        <div key={item.original} className="inline-block group relative">
          <div className={`px-3 py-1.5 rounded-full text-xs font-medium border flex items-center space-x-2 ${colorClass}`}>
            <span className="font-semibold">{item.drug}</span>
            <span className="text-xs opacity-75">({item.reason})</span>
          </div>
          <div className="absolute bottom-full left-1/2 transform -translate-x-1/2 mb-2 px-2 py-1 bg-dark-800 text-white text-xs rounded opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none whitespace-nowrap border border-dark-700 z-10">
            {item.drug}
          </div>
        </div>
      );
    }
    return (
      <div key={item.original} className={`px-3 py-1.5 rounded-full text-xs font-medium border ${colorClass}`}>
        {item.text}
      </div>
    );
  };

  return (
    <div className="mt-6 p-4 bg-dark-900/50 rounded-lg border border-dark-700">
      <h3 className="text-sm font-semibold text-white mb-4">{title}</h3>
      
      <div className="space-y-4">
        {/* Boxed Warnings - Most Critical */}
        {boxedWarnings.length > 0 && (
          <div>
            <h4 className="text-xs font-semibold text-red-400 mb-2 uppercase tracking-wider">🚨 Boxed Warnings</h4>
            <div className="flex flex-wrap gap-2">
              {boxedWarnings.map(item => renderChip(item, 'bg-red-500/10 text-red-400 border-red-500/30 hover:bg-red-500/20 transition-colors'))}
            </div>
          </div>
        )}

        {/* Safety Warnings */}
        {safetyWarnings.length > 0 && (
          <div>
            <h4 className="text-xs font-semibold text-yellow-400 mb-2 uppercase tracking-wider">⚠️ Safety Warnings</h4>
            <div className="flex flex-wrap gap-2">
              {safetyWarnings.map(item => renderChip(item, 'bg-yellow-500/10 text-yellow-400 border-yellow-500/30 hover:bg-yellow-500/20 transition-colors'))}
            </div>
          </div>
        )}

        {/* Other Factors */}
        {otherFactors.length > 0 && (
          <div>
            {showOtherFactorsTitle && (
              <h4 className="text-xs font-semibold text-dark-300 mb-2 uppercase tracking-wider">Other Factors</h4>
            )}
            <div className="flex flex-wrap gap-2">
              {otherFactors.map(item => renderChip(item, 'bg-dark-800 text-dark-200 border-dark-600 hover:bg-dark-700 transition-colors'))}
            </div>
          </div>
        )}

      </div>
    </div>
  );
}
