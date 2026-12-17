from analytics import generate_events, run_etl, get_analytics

def test_big_data_pipeline():
    assert generate_events(10000) == 10000
    report=run_etl()
    assert report["processed"] > 0
    data=get_analytics("180","")
    assert data["total"] > 0
