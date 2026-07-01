import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Input from '../components/ui/Input';
import { Lock } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';

const UpdatePasswordPage = () => {
  const [password, setPassword] = useState('');
  const [isSuccess, setIsSuccess] = useState(false);
  const [isError, setIsError] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const navigate = useNavigate();
  const { updatePassword } = useAuth();

  const handleUpdate = async (e) => {
    e.preventDefault();
    setIsLoading(true);
    
    const result = await updatePassword(password);

    if (result.error) {
      setIsError(true);
      setErrorMessage(result.error.message || 'FAILED TO UPDATE PASSWORD');
      setTimeout(() => setIsError(false), 5000);
    } else {
      setIsSuccess(true);
      setTimeout(() => navigate('/'), 2000);
    }
    setIsLoading(false);
  };

  return (
    <div style={{
      minHeight: '100vh',
      backgroundColor: 'var(--white)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '24px'
    }}>
      <div style={{
        maxWidth: '500px',
        width: '100%',
        backgroundColor: 'var(--white)',
        padding: '48px',
        border: 'var(--border)',
        display: 'flex',
        flexDirection: 'column',
        gap: '32px'
      }}>
        <div>
          <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', textTransform: 'uppercase' }}>
            UPDATE PASSWORD
          </h2>
          <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-dark)', marginTop: '8px' }}>
            ENTER YOUR NEW PASSWORD
          </p>
        </div>

        {isSuccess ? (
          <div style={{
            backgroundColor: 'var(--green)',
            color: 'var(--white)',
            padding: '16px',
            fontFamily: 'var(--font-ui)',
            fontSize: '14px',
            fontWeight: 'bold',
            textAlign: 'center',
            letterSpacing: '0.05em'
          }}>
            PASSWORD UPDATED SUCCESSFULLY
          </div>
        ) : (
          <form onSubmit={handleUpdate} style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            <Input 
              label="NEW ACCESS CODE" 
              type="password" 
              placeholder="••••••••" 
              icon={Lock} 
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              autoComplete="new-password"
            />
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <button 
                type="submit" 
                disabled={isLoading}
                style={{ 
                  width: '100%', 
                  backgroundColor: 'var(--black)',
                  color: 'var(--white)',
                  fontFamily: 'var(--font-ui)',
                  fontSize: '16px',
                  fontWeight: 'bold',
                  letterSpacing: '0.05em',
                  padding: '16px',
                  border: '2px solid var(--black)',
                  cursor: isLoading ? 'wait' : 'pointer',
                  opacity: isLoading ? 0.7 : 1
                }}
              >
                {isLoading ? 'UPDATING...' : 'UPDATE PASSWORD'}
              </button>
              {isError && (
                <div style={{ 
                  fontFamily: 'var(--font-ui)', 
                  fontSize: '12px', 
                  fontWeight: '500', 
                  textTransform: 'uppercase', 
                  color: 'var(--red)',
                  textAlign: 'center'
                }}>
                  {errorMessage}
                </div>
              )}
            </div>
          </form>
        )}
      </div>
    </div>
  );
};

export default UpdatePasswordPage;
