import React from 'react';

const DataTable = ({ columns, data, onRowSelect, selectedRows = [] }) => {
  return (
    <div style={{
      width: '100%',
      overflowX: 'auto',
      border: 'var(--border)',
      backgroundColor: 'var(--white)'
    }}>
      <table style={{
        width: '100%',
        borderCollapse: 'collapse',
        textAlign: 'left'
      }}>
        <thead>
          <tr style={{
            borderBottom: 'var(--border)',
            backgroundColor: 'var(--black)',
            color: 'var(--white)'
          }}>
            {columns.map((col, idx) => (
              <th key={idx} style={{
                padding: '12px 16px',
                fontFamily: 'var(--font-ui)',
                fontSize: '12px',
                fontWeight: '600',
                textTransform: 'uppercase',
                letterSpacing: '0.05em'
              }}>
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.length === 0 ? (
            <tr>
              <td colSpan={columns.length} style={{
                padding: '40px',
                textAlign: 'center',
                fontFamily: 'var(--font-ui)',
                color: 'var(--gray-mid)'
              }}>
                NO DATA AVAILABLE
              </td>
            </tr>
          ) : (
            data.map((row, rowIndex) => {
              const isSelected = selectedRows.includes(row.id);
              return (
                <tr 
                  key={row.id || rowIndex}
                  style={{
                    borderBottom: '1px solid var(--black)',
                    backgroundColor: isSelected ? 'var(--gold-dim)' : 'transparent',
                    transition: 'none', // Instant hover as requested
                    cursor: 'pointer'
                  }}
                  onMouseEnter={(e) => {
                    if (!isSelected) e.currentTarget.style.backgroundColor = 'var(--gray-light)';
                  }}
                  onMouseLeave={(e) => {
                    if (!isSelected) e.currentTarget.style.backgroundColor = 'transparent';
                  }}
                >
                  {columns.map((col, colIndex) => (
                    <td key={colIndex} style={{
                      padding: '16px',
                      fontFamily: 'var(--font-body)',
                      fontSize: '14px',
                      color: 'var(--black)'
                    }}>
                      {col.render ? col.render(row) : row[col.key]}
                    </td>
                  ))}
                </tr>
              );
            })
          )}
        </tbody>
      </table>
    </div>
  );
};

export default DataTable;
