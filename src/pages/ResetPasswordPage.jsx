import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Input from '../components/ui/Input';
import { Mail, ArrowLeft } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';

const ResetPasswordPage = () => {
  const [email, setEmail] = useState('');
  const [isSuccess, setIsSuccess] = useState(false);
  const [isError, setIsError] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const navigate = useNavigate();
  const { resetPassword } = useAuth();

  const handleReset = async (e) => {
    e.preventDefault();
    setIsLoading(true);
    
    const result = await resetPassword(email);

    if (result.error) {
      setIsError(true);
      setErrorMessage(result.error.message || 'FAILED TO SEND RESET EMAIL');
      setTimeout(() => setIsError(false), 5000);
    } else {
      setIsSuccess(true);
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
          <button 
            onClick={() => navigate('/login')}
            style={{
              background: 'none',
              border: 'none',
              padding: 0,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              color: 'var(--gray-dark)',
              fontFamily: 'var(--font-ui)',
              fontSize: '12px',
              fontWeight: 'bold',
              marginBottom: '24px'
            }}
          >
            <ArrowLeft size={16} /> BACK TO LOGIN
          </button>
          
          <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '32px', textTransform: 'uppercase' }}>
            RESET PASSWORD
          </h2>
          <p style={{ fontFamily: 'var(--font-body)', fontSize: '14px', color: 'var(--gray-dark)', marginTop: '8px' }}>
            ENTER YOUR EMAIL TO RECEIVE A RESET LINK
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
            RESET LINK SENT TO EMAIL
          </div>
        ) : (
          <form onSubmit={handleReset} style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            <Input 
              label="WORK EMAIL" 
              type="email" 
              placeholder="operator@company.com" 
              icon={Mail} 
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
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
                {isLoading ? 'SENDING...' : 'SEND RESET LINK'}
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

export default ResetPasswordPage;
