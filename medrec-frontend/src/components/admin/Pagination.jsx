const Pagination = ({ page, totalPages, onPageChange }) => {
  if (totalPages <= 1) {
    return null;
  }

  const handlePrev = () => {
    if (page > 1) {
      onPageChange(page - 1);
    }
  };

  const handleNext = () => {
    if (page < totalPages) {
      onPageChange(page + 1);
    }
  };

  return (
    <div className="flex items-center justify-between mt-4">
      <button
        className="btn-secondary"
        onClick={handlePrev}
        disabled={page <= 1}
      >
        Previous
      </button>
      <p className="text-sm text-dark-300">
        Page {page} of {totalPages}
      </p>
      <button
        className="btn-secondary"
        onClick={handleNext}
        disabled={page >= totalPages}
      >
        Next
      </button>
    </div>
  );
};

export default Pagination;
