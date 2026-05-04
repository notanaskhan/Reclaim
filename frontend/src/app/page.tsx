import Nav from '@/components/landing/Nav'
import HeroSection from '@/components/landing/HeroSection'
import FeaturesSection from '@/components/landing/FeaturesSection'
import PipelineSection from '@/components/landing/PipelineSection'
import CtaSection from '@/components/landing/CtaSection'
import Footer from '@/components/landing/Footer'

export default function LandingPage() {
  return (
    <main className="min-h-screen bg-background">
      <Nav />
      <HeroSection />
      <FeaturesSection />
      <PipelineSection />
      <CtaSection />
      <Footer />
    </main>
  )
}
