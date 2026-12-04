import psycopg
from pathlib import Path
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from config import DATABASE_URL

app = FastAPI(title="Recommendations API")


@app.get("/", include_in_schema=False)
def demo_page():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/companies/{registration_number}/similar")
def similar_companies(
    registration_number: str,
    limit: int = Query(default=5, ge=1, le=20),
):
    registration_number = registration_number.strip().upper()

    with psycopg.connect(
        DATABASE_URL,
        connect_timeout=5,
        row_factory=dict_row,
    ) as connection:
        with connection.cursor() as cursor:
            # Check that the source exists and has an embedding.
            cursor.execute(
                """
                SELECT embedding IS NOT NULL AS has_embedding, industry
                FROM companies
                WHERE registration_number = %s
                """,
                (registration_number,),
            )

            #Source by registration number
            source = cursor.fetchone()

            if source is None:
                raise HTTPException(
                    status_code=404,
                    detail="Company not found",
                )

            if source["has_embedding"]:
                cursor.execute(
                    """
                    WITH source AS (
                        SELECT registration_number, embedding
                        FROM companies
                        WHERE registration_number = %s
                    )
                    SELECT
                        candidate.registration_number,
                        candidate.company_name,
                        candidate.industry,
                        candidate.state,
                        candidate.status,
                        1 - (
                            candidate.embedding <=> source.embedding
                        ) AS similarity,
                        'embedding' AS method
                    FROM companies AS candidate
                    CROSS JOIN source
                    WHERE candidate.registration_number
                            != source.registration_number
                        AND candidate.embedding IS NOT NULL
                        AND candidate.status = 'active'
                    ORDER BY candidate.embedding <=> source.embedding,
                                candidate.registration_number
                    LIMIT %s
                    """,
                    (registration_number, limit),
                )
    
                recommendations = cursor.fetchall()
            elif source["industry"] and source["industry"].strip():
                cursor.execute(
                    """
                    SELECT
                        registration_number,
                        company_name,
                        industry,
                        state,
                        status,
                        NULL AS similarity,
                        'industry' AS method
                    FROM companies
                    WHERE registration_number != %s
                        AND LOWER(TRIM(industry)) = LOWER(TRIM(%s))
                        AND status = 'active'
                    ORDER BY registration_number
                    LIMIT %s
                    """,
                    (registration_number, source["industry"], limit),
                )

                recommendations = cursor.fetchall()
            else:
                return {
                        "registration_number": registration_number,
                        "limit": limit,
                        "count": 0,
                        "recommendations": [],
                        "reason": "No embedding or industry information available for this company.",
                    }

        return {
                "registration_number": registration_number,
                "limit": limit,
                "count": len(recommendations),
                "recommendations": recommendations,
            }
                
