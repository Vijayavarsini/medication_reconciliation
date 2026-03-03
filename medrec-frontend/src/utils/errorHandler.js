import { toast } from 'react-toastify';

/**
 * Extract error message from axios error
 * @param {Error} error
 * @returns {string}
 */
export const getErrorMessage = (error) => {
  if (error.response) {
    // Server responded with error
    return error.response.data?.detail || error.response.data?.message || 'An error occurred';
  } else if (error.request) {
    // Request made but no response
    return 'Network error. Please check your connection.';
  } else {
    // Something else happened
    return error.message || 'An unexpected error occurred';
  }
};

/**
 * Show error toast
 * @param {Error} error
 * @param {string} fallbackMessage
 */
export const showErrorToast = (error, fallbackMessage = 'An error occurred') => {
  const message = getErrorMessage(error);
  toast.error(message || fallbackMessage);
};

/**
 * Show success toast
 * @param {string} message
 */
export const showSuccessToast = (message) => {
  toast.success(message);
};

/**
 * Show info toast
 * @param {string} message
 */
export const showInfoToast = (message) => {
  toast.info(message);
};
