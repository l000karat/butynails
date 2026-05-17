from aiogram.fsm.state import State, StatesGroup


class AdminStates(StatesGroup):
    """Состояния админ-панели."""

    menu = State()
    adding_work_day = State()
    adding_slot_date = State()
    adding_slot_time = State()
    removing_slot_choose_date = State()
    removing_slot_choose_slot = State()
    cancel_booking_choose_date = State()
    cancel_booking_choose_booking = State()
    close_day_choose_date = State()
    view_schedule_choose_date = State()
