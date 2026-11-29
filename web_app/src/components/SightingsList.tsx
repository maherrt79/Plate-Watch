import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { getSightingsPage } from '../services/api';
import { Typography, Box, Paper, TablePagination } from '@mui/material';
import DashboardStats from './Map/DashboardStats';
import { SightingsFilter } from './Sightings/SightingsFilter';
import { SightingsTable } from './Sightings/SightingsTable';
import { SightingsTableSkeleton } from './Sightings/SightingsTableSkeleton';
import { useDebounce } from '../hooks/useDebounce';

export const SightingsList: React.FC = () => {
    const [plateSearch, setPlateSearch] = useState('');
    const [locationId, setLocationId] = useState('');
    const [startDate, setStartDate] = useState('');
    const [endDate, setEndDate] = useState('');
    const [alertType, setAlertType] = useState('All');
    const [page, setPage] = useState(0);
    const [rowsPerPage, setRowsPerPage] = useState(25);

    const debouncedPlateSearch = useDebounce(plateSearch, 500);

    const handlePlateSearchChange = (value: string) => {
        setPlateSearch(value);
        setPage(0);
    };
    const handleLocationIdChange = (value: string) => {
        setLocationId(value);
        setPage(0);
    };
    const handleStartDateChange = (value: string) => {
        setStartDate(value);
        setPage(0);
    };
    const handleEndDateChange = (value: string) => {
        setEndDate(value);
        setPage(0);
    };
    const handleAlertTypeChange = (value: string) => {
        setAlertType(value);
        setPage(0);
    };
    const handleClearFilters = () => {
        setPlateSearch('');
        setLocationId('');
        setStartDate('');
        setEndDate('');
        setAlertType('All');
        setPage(0);
    };

    const { data, isLoading, error } = useQuery({
        queryKey: ['sightings', debouncedPlateSearch, locationId, startDate, endDate, alertType, page, rowsPerPage],
        queryFn: () => getSightingsPage({
            plateNumber: debouncedPlateSearch || undefined,
            locationId: locationId || undefined,
            startDate: startDate ? new Date(startDate).toISOString() : undefined,
            endDate: endDate ? new Date(endDate).toISOString() : undefined,
            hotlistCategory: alertType !== 'All' ? alertType : undefined,
            skip: page * rowsPerPage,
            limit: rowsPerPage,
        }),
        refetchInterval: 5000,
    });

    if (error) {
        return (
            <Typography color="error" align="center">
                Error loading sightings. Is the backend running?
            </Typography>
        );
    }

    const sightings = data?.items ?? [];
    const total = data?.total ?? 0;

    return (
        <Box sx={{ width: '100%' }}>
            <DashboardStats />

            <SightingsFilter
                plateSearch={plateSearch}
                setPlateSearch={handlePlateSearchChange}
                locationId={locationId}
                setLocationId={handleLocationIdChange}
                startDate={startDate}
                setStartDate={handleStartDateChange}
                endDate={endDate}
                setEndDate={handleEndDateChange}
                alertType={alertType}
                setAlertType={handleAlertTypeChange}
                onClearFilters={handleClearFilters}
            />

            {isLoading && !data ? (
                <SightingsTableSkeleton />
            ) : (
                <>
                    <SightingsTable sightings={sightings} />
                    <Paper sx={{ mt: 1 }}>
                        <TablePagination
                            component="div"
                            count={total}
                            page={page}
                            onPageChange={(_, newPage) => setPage(newPage)}
                            rowsPerPage={rowsPerPage}
                            onRowsPerPageChange={(e) => {
                                setRowsPerPage(parseInt(e.target.value, 10));
                                setPage(0);
                            }}
                            rowsPerPageOptions={[25, 50, 100]}
                        />
                    </Paper>
                </>
            )}
        </Box>
    );
};
