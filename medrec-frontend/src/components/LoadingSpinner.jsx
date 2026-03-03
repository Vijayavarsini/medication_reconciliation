import { Loader2 } from 'lucide-react';

/**
 * Loading spinner component
 * @param {Object} props
 * @param {string} [props.size='md'] - Size: 'sm' | 'md' | 'lg'
 * @param {string} [props.className] - Additional classes
 * @param {string} [props.message] - Optional loading message
 */
const LoadingSpinner = ({ size = 'md', className = '', message }) => {
  const sizeClasses = {
    sm: 'w-4 h-4',
    md: 'w-8 h-8',
    lg: 'w-12 h-12',
  };

  return (
    <div className={`flex flex-col items-center justify-center ${className}`}>
      <Loader2 className={`${sizeClasses[size]} animate-spin text-primary-500`} />
      {message && (
        <p className="mt-2 text-sm text-dark-300">{message}</p>
      )}
    </div>
  );
};

export default LoadingSpinner;
