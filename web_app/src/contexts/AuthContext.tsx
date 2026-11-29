import React, { useCallback, useEffect, useState } from 'react';
import {
    clearAuthTokens,
    getCurrentUser,
    getStoredAccessToken,
    loginUser,
    setAuthExpiredHandler,
    type AuthUser,
} from '../services/api';
import { AuthContext } from './AuthContextDefinition';

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
    const [user, setUser] = useState<AuthUser | null>(null);
    const [isLoading, setIsLoading] = useState<boolean>(Boolean(getStoredAccessToken()));

    const logout = useCallback(() => {
        clearAuthTokens();
        setUser(null);
    }, []);

    useEffect(() => {
        setAuthExpiredHandler(() => {
            setUser(null);
        });
        return () => setAuthExpiredHandler(null);
    }, []);

    useEffect(() => {
        const token = getStoredAccessToken();
        if (!token) {
            return;
        }
        let cancelled = false;
        getCurrentUser()
            .then((profile) => {
                if (!cancelled) setUser(profile);
            })
            .catch(() => {
                if (!cancelled) {
                    clearAuthTokens();
                    setUser(null);
                }
            })
            .finally(() => {
                if (!cancelled) setIsLoading(false);
            });
        return () => {
            cancelled = true;
        };
    }, []);

    const login = useCallback(async (username: string, password: string) => {
        const res = await loginUser(username, password);
        setUser(res.user);
    }, []);

    return (
        <AuthContext.Provider
            value={{
                user,
                isAuthenticated: Boolean(user),
                isLoading,
                login,
                logout,
            }}
        >
            {children}
        </AuthContext.Provider>
    );
};
