const StatCard = ({ title, value, subtext, icon }) => {
  return (
    <div className="card p-6 flex items-start justify-between">
      <div>
        <p className="text-dark-300 text-sm mb-2">{title}</p>
        <p className="text-2xl font-bold text-white">{value}</p>
        {subtext && <p className="text-xs text-dark-400 mt-2">{subtext}</p>}
      </div>
      {icon && (
        <div className="w-10 h-10 rounded-lg bg-primary-500/10 text-primary-400 flex items-center justify-center">
          {icon}
        </div>
      )}
    </div>
  );
};

export default StatCard;
