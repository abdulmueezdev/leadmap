import React from 'react';
import Button from './Button';

const EmptyState = ({ title, message, actionText, onAction }) => (
  <div className="empty-state">
    <div className="empty-icon">○</div>
    <h3>{title || "NO DATA FOUND"}</h3>
    <p>{message || "Adjust your filters or run a new scan."}</p>
    {actionText && onAction && (
      <Button variant="primary" onClick={onAction}>
        {actionText}
      </Button>
    )}
  </div>
);

export default EmptyState;
