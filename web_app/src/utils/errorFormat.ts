interface ValidationDetailItem {
    msg?: string;
}

interface ErrorLike {
    response?: {
        data?: {
            detail?: unknown;
        };
    };
    message?: string;
}

export function formatApiError(error: unknown): string {
    if (error && typeof error === 'object') {
        const err = error as ErrorLike;
        const detail = err.response?.data?.detail;
        if (typeof detail === 'string' && detail.trim()) {
            return detail;
        }
        if (Array.isArray(detail)) {
            const messages = detail
                .map((item) => {
                    if (typeof item === 'string') return item;
                    if (item && typeof item === 'object') {
                        const msg = (item as ValidationDetailItem).msg;
                        return typeof msg === 'string' && msg ? msg : JSON.stringify(item);
                    }
                    return '';
                })
                .filter(Boolean);
            if (messages.length > 0) {
                return messages.join('; ');
            }
        }
        if (detail && typeof detail === 'object') {
            return JSON.stringify(detail);
        }
        if (typeof err.message === 'string' && err.message.trim()) {
            return err.message;
        }
    }
    return 'An unexpected error occurred';
}
