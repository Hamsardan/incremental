from knowledgehub.memory.conversation import (
    create_session,
    check_session,
    save_message,
    get_history
)


def test_same_user_same_session():
    assert create_session("test_user_1") == create_session("test_user_1")


def test_different_users():
    assert create_session("test_user_1") != create_session("test_user_2")


def test_session_ownership():
    session = create_session("test_user_1")

    assert check_session("test_user_1", session)
    assert not check_session("test_user_2", session)


def test_memory():
    session = create_session("test_user_memory")

    save_message(session, "user", "Hello")

    assert ("user", "Hello") in get_history(session)