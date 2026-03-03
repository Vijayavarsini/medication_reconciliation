import clsx from 'clsx';

/**
 * Empty State Component
 * @param {Object} props
 * @param {React.ReactNode} props.icon - Icon component
 * @param {string} props.title - Title text
 * @param {string} [props.description] - Optional description
 * @param {React.ReactNode} [props.action] - Optional action button
 * @param {string} [props.className] - Additional classes
 */
export default function EmptyState({ icon, title, description, action, className }) {
  return (
    <div className={clsx('text-center py-12', className)}>
      {icon && (
        <div className="w-16 h-16 mx-auto mb-4 text-dark-600 flex items-center justify-center">
          {icon}
        </div>
      )}
      <h3 className="text-lg font-semibold text-white mb-2">{title}</h3>
      {description && (
        <p className="text-dark-400 text-sm mb-4 max-w-md mx-auto">
          {description}
        </p>
      )}
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}
